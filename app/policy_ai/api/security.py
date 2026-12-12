"""API tokens for scripts, and in-process rate limiting.

People sign in with accounts (``workspace/accounts.py``). Limits are kept in memory,
which suits the single API process this app runs as; several processes would each
keep their own count.
"""
from __future__ import annotations

import hmac
import json
import threading
import time
from collections import defaultdict, deque


def parse_api_keys(raw: str) -> dict[str, str]:
    """Parse the ``api_keys`` JSON string into {token: identity}."""
    if not raw or not raw.strip():
        return {}
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError("API_KEYS must be valid JSON object mapping token->identity") from exc
    if not isinstance(data, dict):
        raise ValueError("API_KEYS must be a JSON object")
    out: dict[str, str] = {}
    for token, identity in data.items():
        if not isinstance(token, str) or not token:
            raise ValueError("API_KEYS tokens must be non-empty strings")
        out[token] = str(identity)
    return out


class RateLimiter:
    """Sliding-window counter per key. A limit of 0 turns it off."""

    def __init__(self, limit: int, window_seconds: float = 60.0) -> None:
        self.limit = limit
        self.window = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def hit(self, key: str) -> tuple[bool, int]:
        """Register a hit for ``key``.

        Returns (allowed, retry_after_seconds). When allowed, retry_after is 0.
        """
        if self.limit <= 0:
            return True, 0
        now = time.monotonic()
        with self._lock:
            if len(self._hits) > 10_000:  # forget keys with nothing recent
                for old in [k for k, times in self._hits.items() if not times or now - times[-1] > self.window]:
                    del self._hits[old]
            dq = self._hits[key]
            # Drop entries outside the window.
            while dq and now - dq[0] > self.window:
                dq.popleft()
            if len(dq) >= self.limit:
                retry_after = max(1, int(self.window - (now - dq[0])) + 1)
                return False, retry_after
            dq.append(now)
            return True, 0

    def blocked_for(self, key: str) -> int:
        """Seconds until ``key`` is under the limit again, without counting a hit."""
        now = time.monotonic()
        with self._lock:
            recent = [t for t in self._hits.get(key, ()) if now - t <= self.window]
        return 0 if len(recent) < self.limit else max(1, int(self.window - (now - recent[0])))

    def forget(self, key: str) -> None:
        with self._lock:
            self._hits.pop(key, None)

    def clear(self) -> None:
        with self._lock:
            self._hits.clear()


class AuthResolver:
    """Resolves a bearer token to a name, or None if it is not configured."""

    def __init__(self, access_token: str, api_keys_raw: str) -> None:
        self.keys = parse_api_keys(api_keys_raw) or ({access_token: "admin"} if access_token else {})

    def resolve(self, token: str) -> str | None:
        for known, name in self.keys.items():
            if hmac.compare_digest(known.encode(), token.encode()):
                return name
        return None
