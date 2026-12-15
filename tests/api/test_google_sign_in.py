"""Google sign-in against a stand-in for Google that signs real tokens."""
from __future__ import annotations

import base64
import hashlib
import json
import time
from urllib.parse import parse_qs, urlsplit

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, text

from policy_ai.api.google_routes import FLOW_COOKIE
from policy_ai.api.main import create_app
from policy_ai.app import get_app
from policy_ai.core.config import Settings
from policy_ai.db.models import User

PASSWORD = "a long enough password"
CLIENT = "client-1.apps.example"
HOME = "http://localhost:3000"
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OTHER_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


class FakeGoogle:
    """Answers the three addresses the app calls, and checks the app's side of the exchange."""

    def __init__(self):
        self.claims, self.key, self.kid, self.algorithm = {}, KEY, "key-1", "RS256"
        self.challenge = self.nonce = ""
        self.calls, self.down = [], False

    def get(self, url, **_):
        self.calls.append(url)
        if self.down:
            raise httpx.ConnectTimeout("down")
        if url.endswith("openid-configuration"):
            body = {
                "issuer": "https://accounts.google.com",
                "authorization_endpoint": "https://accounts.google.com/auth",
                "token_endpoint": "https://google.test/token",
                "jwks_uri": "https://google.test/keys",
            }
        else:
            public = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(KEY.public_key()))
            body = {"keys": [{**public, "kid": self.kid, "alg": "RS256", "use": "sig"}]}
        return httpx.Response(200, json=body, request=httpx.Request("GET", url))

    def post(self, url, data, **_):
        proof = base64.urlsafe_b64encode(hashlib.sha256(data["code_verifier"].encode()).digest()).rstrip(b"=").decode()
        valid = proof == self.challenge and data["client_secret"] == "shh" and data["redirect_uri"] == f"{HOME}/api/google/callback"
        now = int(time.time())
        claims = {"iss": "https://accounts.google.com", "aud": CLIENT, "iat": now, "exp": now + 3600, "nonce": self.nonce}
        claims |= {"email_verified": True, **self.claims}
        key = "x" * 32 if self.algorithm == "HS256" else self.key
        token = jwt.encode({k: v for k, v in claims.items() if v is not None}, key, self.algorithm, headers={"kid": "key-1"})
        return httpx.Response(200 if valid else 400, json={"id_token": token}, request=httpx.Request("POST", url))


@pytest.fixture
def google(monkeypatch):
    fake = FakeGoogle()
    monkeypatch.setattr("policy_ai.workspace.google.httpx.get", fake.get)
    monkeypatch.setattr("policy_ai.workspace.google.httpx.post", fake.post)
    return fake


def build(tmp_path, **extra):
    options = {"google_client_id": CLIENT, "google_client_secret": "shh", **extra}
    return create_app(Settings(data_dir=tmp_path / "data", qdrant_url="http://127.0.0.1:1", **options))


@pytest.fixture
def api(tmp_path, google):
    return build(tmp_path)


def person(sub, email, **more):
    return {"sub": sub, "email": email, "name": "", **more}


ADA = person("g-ada", "ada@acme.example", name="Ada Osei", hd="acme.example")
SAM = person("g-sam", "sam@acme.example", name="Sam Reyes", hd="acme.example")


def begin(client, google, **body):
    response = client.post("/api/google/start", json=body)
    assert response.status_code == 200, response.text
    query = {k: v[0] for k, v in parse_qs(urlsplit(response.json()["url"]).query).items()}
    google.challenge, google.nonce = query["code_challenge"], query["nonce"]
    return query


def come_back(client, query, **changes):
    params = {"state": query["state"], "code": "one-time", **changes}
    response = client.get("/api/google/callback", params=params, follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"].startswith(f"{HOME}/")
    return response.headers["location"].removeprefix(HOME)


def enter(client, google, claims, **body):
    google.claims = claims
    return come_back(client, begin(client, google, **body))


@pytest.fixture
def ada(api, google):
    client = TestClient(api)
    assert enter(client, google, ADA, intent="setup") == "/admin"
    return client


def invite(ada, email, role="employee"):
    return ada.post("/api/people", json={"emails": [email], "role": role}).json()["items"][0]["token"]


def whoami(client):
    response = client.get("/api/me")
    return response.json()["user"] if response.status_code == 200 else None


# --------------------------------------------------------------------- who gets in
def test_setting_up_with_google(api, ada, google):
    me = ada.get("/api/me").json()
    assert (me["user"]["name"], me["user"]["role"], me["workspace"]["name"], me["setup"]) == ("Ada Osei", "admin", "Acme", "active")
    again = TestClient(api)
    assert enter(again, google, person("g-eve", "eve@gmail.com"), intent="setup") == "/admin?google=already_set_up"
    assert whoami(again) is None
    assert enter(TestClient(api), google, ADA) == "/#ask"


def test_the_request_asks_for_identity_only(api, google):
    client = TestClient(api)
    query = begin(client, google)
    assert query["scope"] == "openid email profile" and query["code_challenge_method"] == "S256"
    assert query["redirect_uri"] == f"{HOME}/api/google/callback"
    assert "access_type" not in query  # no refresh token
    cookie = client.post("/api/google/start", json={}, headers={"Host": "evil.example"}).headers["set-cookie"]
    assert "HttpOnly" in cookie and "SameSite=lax" in cookie and "Path=/api/google" in cookie


def test_strangers_are_refused_and_invited_people_need_no_link(api, ada, google):
    stranger = TestClient(api)
    assert enter(stranger, google, SAM) == "/?google=no_account"
    assert whoami(stranger) is None
    invite(ada, "sam@acme.example")
    assert enter(stranger, google, SAM) == "/#ask"
    assert whoami(stranger)["name"] == "Sam Reyes" and whoami(stranger)["role"] == "employee"
    listed = next(p for p in ada.get("/api/people").json()["items"] if p["email"] == "sam@acme.example")
    assert listed["joined"] and listed["google"]


def test_an_address_google_does_not_run_needs_the_link(api, ada, google):
    """email_verified can be years old for an address hosted elsewhere."""
    outside = person("g-lee", "lee@elsewhere.example")
    token = invite(ada, "lee@elsewhere.example")
    client = TestClient(api)
    assert enter(client, google, outside) == "/?google=link_needed"
    assert enter(client, google, outside, intent="join", token=token) == "/#ask"
    assert enter(TestClient(api), google, outside) == "/#ask"  # connected from now on


def test_an_invitation_only_fits_the_invited_address(api, ada, google):
    token = invite(ada, "sam@acme.example")
    client = TestClient(api)
    assert enter(client, google, person("g-eve", "eve@gmail.com"), intent="join", token=token) == f"/?google=wrong_account#join/{token}"
    assert whoami(client) is None
    assert client.post("/api/google/start", json={"intent": "join", "token": "made-up"}).status_code == 404


def test_the_google_id_decides_not_the_address(api, ada, google):
    invite(ada, "sam@acme.example")
    enter(TestClient(api), google, SAM)
    moved = TestClient(api)
    assert enter(moved, google, {**SAM, "email": "sam.reyes@acme.example"}) == "/#ask"
    assert whoami(moved)["email"] == "sam@acme.example"
    successor = TestClient(api)  # someone new was given Sam's old address
    assert enter(successor, google, {**SAM, "sub": "g-new-hire"}) == "/?google=wrong_account"


def test_removed_people_stay_out(api, ada, google):
    invite(ada, "sam@acme.example")
    sam = TestClient(api)
    enter(sam, google, SAM)
    ada.patch(f"/api/people/{whoami(sam)['id']}", json={"active": False})
    assert whoami(sam) is None
    assert enter(sam, google, SAM) == "/?google=no_account"


def test_connecting_google_keeps_the_password_and_a_reset_link_ends_it(api, ada, google):
    token = invite(ada, "sam@acme.example")
    first = TestClient(api)
    first.post("/api/links/accept", json={"token": token, "name": "Sam", "password": PASSWORD})
    assert enter(TestClient(api), google, SAM) == "/#ask"
    login = {"email": "sam@acme.example", "password": PASSWORD}
    assert TestClient(api).post("/api/sign-in", json=login).status_code == 200
    reset = ada.post(f"/api/people/{whoami(first)['id']}/link").json()["token"]
    assert enter(TestClient(api), google, SAM, intent="join", token=reset) == "/#ask"
    assert whoami(first) is None
    assert TestClient(api).post("/api/sign-in", json=login).status_code == 401


def test_a_google_account_has_no_password_to_guess(api, ada):
    for password in ("", " ", "None"):
        assert TestClient(api).post("/api/sign-in", json={"email": ADA["email"], "password": password}).status_code in {401, 422}


def test_joining_by_company_domain(tmp_path, google):
    api = build(tmp_path, google_signup_domain="@Acme.example")
    enter(TestClient(api), google, ADA, intent="setup")
    sam = TestClient(api)
    assert enter(sam, google, SAM) == "/#ask"
    assert whoami(sam)["role"] == "employee"
    lookalike = {"sub": "g-x", "email": "x@acme.example", "hd": None}  # right address, not in the organisation
    assert enter(TestClient(api), google, lookalike) == "/?google=no_account"
    assert enter(TestClient(api), google, person("g-y", "y@gmail.com")) == "/?google=no_account"


def test_google_admins_count_as_admins(api, ada, google):
    """Otherwise the last-admin rule would ignore people without a password."""
    invite(ada, "sam@acme.example", role="admin")
    enter(TestClient(api), google, SAM)
    me = whoami(ada)["id"]
    assert ada.patch(f"/api/people/{me}", json={"role": "employee"}).status_code == 200


def test_the_setup_code_is_checked_before_and_after(tmp_path, google):
    api = build(tmp_path, setup_code="open-sesame")
    client = TestClient(api)
    assert client.post("/api/google/start", json={"intent": "setup"}).status_code == 403
    # A sign-in attempt whose cookie was edited into a setup attempt.
    query = begin(client, google)
    flow = json.loads(base64.urlsafe_b64decode(client.cookies[FLOW_COOKIE]))
    forged = base64.urlsafe_b64encode(json.dumps({**flow, "intent": "setup"}).encode()).decode()
    client.cookies.clear()
    client.cookies.set(FLOW_COOKIE, forged, path="/api/google")
    google.claims = ADA
    assert come_back(client, query) == "/admin?google=wrong_setup_code"
    assert enter(client, google, ADA, intent="setup", setup_code="open-sesame") == "/admin"


def test_setup_codes_cannot_be_guessed_quickly(tmp_path):
    client = TestClient(build(tmp_path, setup_code="open-sesame"))
    body = {"intent": "setup", "setup_code": "wrong"}
    assert [client.post("/api/google/start", json=body).status_code for _ in range(11)] == [403] * 10 + [429]


# ------------------------------------------------------------------------ forgeries
def test_state_ties_the_return_to_this_browser(api, ada, google):
    google.claims = ADA
    query = begin(TestClient(api), google)
    assert come_back(TestClient(api), query) == "/?google=expired"  # another browser
    client = TestClient(api)
    query = begin(client, google)
    assert come_back(client, query, state="guess") == "/?google=expired"
    query = begin(client, google)
    assert come_back(client, query) == "/#ask"
    assert come_back(client, query) == "/?google=expired"  # used once


@pytest.mark.parametrize("cookie", ["", "not base64!", "e30=", "W10=", "eyJzdGF0ZSI6IDF9", "é"])
def test_broken_cookies(api, cookie):
    client = TestClient(api)
    headers = {"Cookie": f"{FLOW_COOKIE}={cookie}".encode()}
    response = client.get("/api/google/callback?state=&code=x", headers=headers, follow_redirects=False)
    assert response.headers["location"] == f"{HOME}/?google=expired"


@pytest.mark.parametrize(
    "change",
    [
        {"nonce": "another"},
        {"nonce": None},
        {"aud": "another-app"},
        {"azp": "another-app"},
        {"iss": "https://accounts.evil.example"},
        {"exp": int(time.time()) - 3600},
        {"exp": None},
        {"sub": None},
    ],
)
def test_bad_claims_are_rejected(api, ada, google, change):
    client = TestClient(api)
    assert enter(client, google, {**ADA, **change}) == "/?google=failed"
    assert whoami(client) is None


def test_bad_signatures_are_rejected(api, ada, google):
    google.key = OTHER_KEY
    assert enter(TestClient(api), google, ADA) == "/?google=failed"
    google.algorithm = "HS256"
    assert enter(TestClient(api), google, ADA) == "/?google=failed"


def test_unverified_addresses_are_rejected(api, ada, google):
    assert enter(TestClient(api), google, {**ADA, "email_verified": False}) == "/?google=unverified_email"


def test_pkce_is_enforced_by_the_exchange(api, ada, google):
    google.claims = ADA
    client = TestClient(api)
    query = begin(client, google)
    google.challenge = "for another verifier"
    assert come_back(client, query) == "/?google=failed"


# ------------------------------------------------------------------- things go wrong
def test_cancelling_and_outages(api, ada, google):
    client = TestClient(api)
    query = begin(client, google)
    assert come_back(client, query, code="", error="access_denied") == "/?google=cancelled"
    query = begin(client, google)
    assert come_back(client, query, code="", error="<script>") == "/?google=failed"
    get_app().google._cache.clear()
    google.down = True
    assert client.post("/api/google/start", json={}).status_code == 503


def test_new_google_keys_are_fetched(api, ada, google):
    service = get_app().google
    url = "https://google.test/keys"
    service._cache[url] = (time.monotonic(), {"keys": []})
    assert enter(TestClient(api), google, ADA) == "/#ask"


def test_start_explains_a_wrong_address_and_refuses_other_sites(api):
    client = TestClient(api)
    wrong = client.post("/api/google/start", json={}, headers={"Origin": "http://127.0.0.1:3000"})
    assert wrong.status_code == 409 and HOME in wrong.json()["error"]["message"]
    assert client.post("/api/google/start", json={}, headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403


# ---------------------------------------------------------------------- configuration
def test_off_by_default(tmp_path):
    client = TestClient(create_app(Settings(data_dir=tmp_path / "data", qdrant_url="http://127.0.0.1:1")))
    assert client.get("/api/workspace").json()["google"] is False
    assert client.post("/api/google/start", json={}).status_code == 404
    assert client.get("/api/google/callback", follow_redirects=False).headers["location"] == f"{HOME}/?google=failed"


@pytest.mark.parametrize(
    "bad",
    [
        {"google_client_secret": ""},
        {"public_url": "http://policies.example.com"},
        {"public_url": "https://policies.example.com/app"},
        {"public_url": "policies.example.com"},
    ],
)
def test_bad_settings_stop_startup(bad):
    with pytest.raises(ValueError, match="GOOGLE|PUBLIC_URL"):
        Settings(**{"google_client_id": CLIENT, "google_client_secret": "shh", **bad})


def test_older_databases_get_the_column_and_its_unique_index(tmp_path):
    path = tmp_path / "data"
    create_app(Settings(data_dir=path, qdrant_url="http://127.0.0.1:1"))
    url = f"sqlite:///{(path / 'policy_pulse.db').as_posix()}"
    engine = create_engine(url)
    with engine.begin() as db:
        db.execute(text("DROP INDEX ux_users_google_sub"))
        db.execute(text("ALTER TABLE users DROP COLUMN google_sub"))
    create_app(Settings(data_dir=path, qdrant_url="http://127.0.0.1:1"))
    assert any(i["name"] == "ux_users_google_sub" and i["unique"] for i in inspect(engine).get_indexes("users"))
    assert User.__table__.c.google_sub.name in {c["name"] for c in inspect(engine).get_columns("users")}


def test_hr_sign_in_returns_to_the_hr_dashboard(api, google):
    client = TestClient(api)
    enter(client, google, ADA, intent="setup")
    assert enter(TestClient(api), google, ADA, intent="hr-sign-in") == "/admin"
    assert enter(TestClient(api), google, ADA) == "/#ask"


def test_anyone_can_sign_up_as_an_employee_only_on_a_public_demo(tmp_path, google):
    closed = build(tmp_path / "closed")
    enter(TestClient(closed), google, ADA, intent="setup")
    assert TestClient(closed).post("/api/google/start", json={"intent": "signup"}).status_code == 403

    demo = build(tmp_path / "demo", guest_access=True)
    enter(TestClient(demo), google, ADA, intent="setup")
    newcomer = TestClient(demo)
    assert enter(newcomer, google, person("g-eve", "eve@gmail.com", name="Eve")) == "/?google=no_account"
    assert enter(newcomer, google, person("g-eve", "eve@gmail.com", name="Eve"), intent="signup") == "/#ask"
    assert newcomer.get("/api/me").json()["user"]["role"] == "employee"
