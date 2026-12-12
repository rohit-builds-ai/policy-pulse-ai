"""Sign in with Google: the OpenID Connect authorization code flow, run on the server.

Google proves who someone is. Whether they may come in is decided in ``accounts.py``.
Only identity is requested (no access to mail or files) and no Google token is kept.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import threading
import time
from dataclasses import asdict, dataclass
from typing import Any
from urllib.parse import urlencode

import httpx
import jwt

from policy_ai.core.config import Settings
from policy_ai.core.logging import get_logger

logger = get_logger("policy_ai.workspace.google")

FLOW_SECONDS = 600
_CACHE_SECONDS = 3600
_TIMEOUT_S = 10.0
_CLOCK_SKEW_S = 60


class GoogleError(Exception):
    """``code`` is one the sign-in page has a message for. Details stay in the log."""

    def __init__(self, code: str, detail: str = "") -> None:
        super().__init__(code)
        self.code, self.detail = code, detail


@dataclass(frozen=True)
class GoogleIdentity:
    sub: str  # Google's permanent id for the account; addresses can change hands
    email: str
    name: str
    hosted_domain: str | None  # set only for Google Workspace accounts

    @property
    def owns_email(self) -> bool:
        """Whether Google itself runs this mailbox, so signing in proves ownership today.

        For any other address it was checked once, perhaps years ago.
        """
        return self.email.endswith("@gmail.com") or self.hosted_domain is not None


@dataclass(frozen=True)
class Flow:
    """One attempt to sign in. It lives in the browser's own cookie, for ten minutes."""

    state: str
    nonce: str
    verifier: str
    intent: str  # sign-in | setup | join
    secret: str = ""  # the setup code or invitation token, checked again on return

    @classmethod
    def new(cls, intent: str, secret: str = "") -> Flow:
        return cls(secrets.token_urlsafe(32), secrets.token_urlsafe(32), secrets.token_urlsafe(48), intent, secret)

    def pack(self) -> str:
        return base64.urlsafe_b64encode(json.dumps(asdict(self)).encode()).decode()

    @classmethod
    def unpack(cls, cookie: str) -> Flow | None:
        try:
            fields = json.loads(base64.urlsafe_b64decode(cookie.encode()))
            return cls(**fields) if all(isinstance(v, str) for v in fields.values()) else None
        except (ValueError, TypeError, AttributeError):
            return None

    def matches(self, state: str) -> bool:
        return bool(self.state) and hmac.compare_digest(self.state.encode(), state.encode())


class GoogleSignIn:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._lock = threading.Lock()
        self._cache: dict[str, tuple[float, dict[str, Any]]] = {}

    @property
    def redirect_uri(self) -> str:
        """From configuration, never from the request, so a forged Host header changes nothing."""
        return f"{self.settings.public_url}/api/google/callback"

    def authorization_url(self, flow: Flow, login_hint: str = "") -> str:
        challenge = base64.urlsafe_b64encode(hashlib.sha256(flow.verifier.encode()).digest()).rstrip(b"=").decode()
        query = {
            "client_id": self.settings.google_client_id,
            "redirect_uri": self.redirect_uri,
            "response_type": "code",
            "scope": "openid email profile",
            "state": flow.state,
            "nonce": flow.nonce,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
            "prompt": "select_account",  # on a shared computer, don't pick the last person
        }
        if login_hint:
            query["login_hint"] = login_hint
        return f"{self._discover()['authorization_endpoint']}?{urlencode(query)}"

    def identify(self, code: str, flow: Flow) -> GoogleIdentity:
        """Exchange the one-time code, and check every claim that matters."""
        form = {
            "code": code,
            "client_id": self.settings.google_client_id,
            "client_secret": self.settings.google_client_secret,
            "redirect_uri": self.redirect_uri,
            "grant_type": "authorization_code",
            "code_verifier": flow.verifier,
        }
        try:
            # Not retried: a code works once.
            response = httpx.post(self._discover()["token_endpoint"], data=form, timeout=_TIMEOUT_S)
            response.raise_for_status()
            token = response.json()["id_token"]
        except httpx.HTTPStatusError as exc:
            raise GoogleError("failed", f"token endpoint returned {exc.response.status_code}") from None
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
            raise GoogleError("unavailable", type(exc).__name__) from None
        return self._read(token, flow.nonce)

    def _read(self, token: str, nonce: str) -> GoogleIdentity:
        client_id = self.settings.google_client_id
        try:
            claims = jwt.decode(
                token,
                self._signing_key(token),
                algorithms=["RS256"],
                audience=client_id,
                leeway=_CLOCK_SKEW_S,
                options={"require": ["exp", "iat", "iss", "aud", "sub"], "verify_iss": False},
            )
        except (jwt.PyJWTError, ValueError) as exc:
            raise GoogleError("failed", f"id token rejected: {type(exc).__name__}") from None
        issuer = self._discover()["issuer"]
        if claims["iss"] not in {issuer, issuer.removeprefix("https://")}:  # Google uses both forms
            raise GoogleError("failed", "wrong issuer")
        if claims.get("azp", client_id) != client_id:
            raise GoogleError("failed", "issued to another app")
        if not hmac.compare_digest(str(claims.get("nonce", "")).encode(), nonce.encode()):
            raise GoogleError("failed", "wrong nonce")
        email = str(claims.get("email") or "").strip().lower()
        if not email or claims.get("email_verified") not in (True, "true"):
            raise GoogleError("unverified_email")
        hosted = str(claims.get("hd") or "").strip().lower() or None
        return GoogleIdentity(str(claims["sub"]), email, str(claims.get("name") or "").strip()[:120], hosted)

    # ---------------------------------------------------------- Google's metadata
    def _fetch(self, url: str, *, fresh: bool = False) -> dict[str, Any]:
        with self._lock:
            kept = self._cache.get(url)
            if kept and not fresh and time.monotonic() - kept[0] < _CACHE_SECONDS:
                return kept[1]
            try:
                response = httpx.get(url, timeout=_TIMEOUT_S)
                response.raise_for_status()
                data = response.json()
            except (httpx.HTTPError, ValueError) as exc:
                raise GoogleError("unavailable", type(exc).__name__) from None
            self._cache[url] = (time.monotonic(), data)
            return data

    def _discover(self) -> dict[str, Any]:
        return self._fetch(self.settings.google_discovery_url)

    def _signing_key(self, token: str) -> Any:
        key_id = jwt.get_unverified_header(token).get("kid")
        for fresh in (False, True):  # an unknown id usually means Google changed its keys
            for key in self._fetch(self._discover()["jwks_uri"], fresh=fresh).get("keys", []):
                if key.get("kid") == key_id and key.get("kty") == "RSA":
                    return jwt.PyJWK(key, algorithm="RS256").key
        raise GoogleError("failed", "unknown signing key")
