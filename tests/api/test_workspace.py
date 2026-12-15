"""Accounts, permissions, privacy and the HR loop, through the HTTP API."""
from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from policy_ai.api.main import create_app
from policy_ai.app import get_app
from policy_ai.core.config import Settings
from policy_ai.db.models import HrRequest, QueryRecord, User, UserSession

PASSWORD = "a long enough password"
OWNER = {"company": "Larkfield", "name": "Ada Admin", "email": "Ada@Example.com", "password": PASSWORD}


@pytest.fixture
def api(tmp_path):
    return create_app(Settings(data_dir=tmp_path / "data", qdrant_url="http://127.0.0.1:1"))


@pytest.fixture
def admin(api):
    client = TestClient(api)
    assert client.post("/api/setup", json={**OWNER, "samples": True}).status_code == 201
    return client


def join(api, admin, email="sam@example.com", role="employee"):
    token = admin.post("/api/people", json={"emails": [email], "role": role}).json()["items"][0]["token"]
    client = TestClient(api)
    accepted = client.post("/api/links/accept", json={"token": token, "name": "Sam Staff", "password": PASSWORD})
    assert accepted.status_code == 200
    return client


@pytest.fixture
def employee(api, admin):
    return join(api, admin)


def ask(client, question):
    response = client.post("/api/queries", json={"question": question})
    assert response.status_code == 200, response.text
    return response.json()


# -------------------------------------------------------------------- setup
def test_setup_happens_once(api):
    client = TestClient(api)
    assert client.get("/api/workspace").json() == {"set_up": False, "name": None, "setup_code_required": False, "google": False, "guest_access": False, "public_demo": False}
    assert client.post("/api/setup", json={**OWNER, "password": "short"}).status_code == 422
    assert client.post("/api/setup", json=OWNER).status_code == 201
    me = client.get("/api/me").json()
    assert me["user"]["role"] == "admin" and me["user"]["email"] == "ada@example.com"
    assert client.get("/api/documents").json()["total"] == 0
    again = TestClient(api).post("/api/setup", json={**OWNER, "email": "eve@example.com"})
    assert again.status_code == 409


def test_setup_code_is_required_when_configured(tmp_path):
    client = TestClient(create_app(Settings(data_dir=tmp_path / "data", setup_code="open-sesame")))
    assert client.get("/api/workspace").json()["setup_code_required"] is True
    assert client.post("/api/setup", json=OWNER).status_code == 403
    assert client.post("/api/setup", json={**OWNER, "setup_code": "open-sesame"}).status_code == 201


def test_samples_can_be_added_and_removed(admin):
    documents = admin.get("/api/documents").json()["items"]
    assert {d["title"] for d in documents} == {
        "Employee handbook", "Leave policy", "Benefits guide", "Information security",
    }
    assert admin.get("/api/me").json()["workspace"]["suggestions"]
    for question in admin.get("/api/me").json()["workspace"]["suggestions"]:
        assert ask(admin, question)["abstained"] is False, question
    assert admin.delete("/api/samples").json() == {"removed": 4}
    assert admin.get("/api/documents").json()["total"] == 0
    assert admin.get("/api/me").json()["workspace"]["suggestions"] == []


# ----------------------------------------------------------------- sessions
def test_sign_in_and_out(api, admin):
    client = TestClient(api)
    assert client.get("/api/me").status_code == 401
    assert client.post("/api/sign-in", json={"email": "ada@example.com", "password": "wrong"}).status_code == 401
    response = client.post("/api/sign-in", json={"email": " ADA@example.com ", "password": PASSWORD})
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie and "secure" not in cookie
    token = client.cookies["pp_session"]
    assert client.get("/api/me").status_code == 200
    client.post("/api/sign-out")
    assert client.get("/api/me").status_code == 401
    # The old token is dead on the server too, not just forgotten by the browser.
    assert TestClient(api, cookies={"pp_session": token}).get("/api/me").status_code == 401


def test_cookie_is_secure_behind_https(api, admin):
    response = TestClient(api).post(
        "/api/sign-in",
        json={"email": "ada@example.com", "password": PASSWORD},
        headers={"X-Forwarded-Proto": "https"},
    )
    assert "secure" in response.headers["set-cookie"].lower()


def test_expired_session_is_rejected(admin):
    with get_app().session_factory() as db:
        db.query(UserSession).update({"expires_at": datetime.now(UTC) - timedelta(minutes=1)})
        db.commit()
    assert admin.get("/api/me").status_code == 401


def test_password_guessing_is_slowed(api, admin):
    client = TestClient(api)
    attempt = {"email": "ada@example.com", "password": "wrong"}
    codes = [client.post("/api/sign-in", json=attempt).status_code for _ in range(11)]
    assert codes == [401] * 10 + [429]
    # Even the right password waits, but other people are not affected.
    assert client.post("/api/sign-in", json={**attempt, "password": PASSWORD}).status_code == 429
    assert client.post("/api/sign-in", json={**attempt, "email": "x@example.com"}).status_code == 401


def test_no_secret_is_stored_in_the_clear(admin, employee):
    with get_app().session_factory() as db:
        stored = " ".join(
            str(value)
            for model in (User, UserSession)
            for row in db.query(model)
            for value in vars(row).values()
        )
    assert PASSWORD not in stored
    assert admin.cookies["pp_session"] not in stored


def test_other_websites_cannot_use_a_session(admin):
    for site in ("cross-site", "same-site"):
        response = admin.post("/api/queries", json={"question": "leave"}, headers={"Sec-Fetch-Site": site})
        assert response.status_code == 403
    assert admin.post("/api/sign-out", headers={"Sec-Fetch-Site": "same-origin"}).status_code == 200


# ------------------------------------------------------------------- people
def test_invitation_links_work_once_and_expire(api, admin):
    invited = admin.post("/api/people", json={"emails": ["jo.lee@example.com", "JO.LEE@example.com"]}).json()["items"]
    assert len(invited) == 1 and invited[0]["name"] == "Jo Lee" and invited[0]["joined"] is False
    token = invited[0]["token"]
    client = TestClient(api)
    assert client.post("/api/links/check", json={"token": token}).json()["email"] == "jo.lee@example.com"
    body = {"token": token, "name": "Jo", "password": PASSWORD}
    assert client.post("/api/links/accept", json=body).status_code == 200
    assert client.get("/api/me").json()["user"]["role"] == "employee"
    assert client.post("/api/links/accept", json=body).status_code == 404

    fresh = admin.post(f"/api/people/{invited[0]['id']}/link").json()["token"]
    with get_app().session_factory() as db:
        db.query(User).update({"link_expires": datetime.now(UTC) - timedelta(minutes=1)})
        db.commit()
    assert client.post("/api/links/check", json={"token": fresh}).status_code == 404


def test_one_bad_address_saves_nobody(admin):
    assert admin.post("/api/people", json={"emails": ["ok@example.com", "not-an-email"]}).status_code == 422
    assert admin.post("/api/people", json={"emails": ["ada@example.com"]}).status_code == 409
    assert len(admin.get("/api/people").json()["items"]) == 1


def test_password_reset_signs_out_other_devices(api, admin, employee):
    user_id = employee.get("/api/me").json()["user"]["id"]
    token = admin.post(f"/api/people/{user_id}/link").json()["token"]
    other = TestClient(api)
    assert other.post("/api/links/accept", json={"token": token, "name": "Sam", "password": PASSWORD}).status_code == 200
    assert employee.get("/api/me").status_code == 401


def test_deactivating_someone_ends_access_at_once(api, admin, employee):
    user_id = employee.get("/api/me").json()["user"]["id"]
    assert admin.patch(f"/api/people/{user_id}", json={"active": False}).json()["active"] is False
    assert employee.get("/api/me").status_code == 401
    sign_in = TestClient(api).post("/api/sign-in", json={"email": "sam@example.com", "password": PASSWORD})
    assert sign_in.status_code == 401


def test_the_last_admin_cannot_be_removed(api, admin):
    user_id = admin.get("/api/me").json()["user"]["id"]
    # An invited admin who never joined does not count.
    admin.post("/api/people", json={"emails": ["pending@example.com"], "role": "admin"})
    assert admin.patch(f"/api/people/{user_id}", json={"active": False}).status_code == 409
    assert admin.patch(f"/api/people/{user_id}", json={"role": "employee"}).status_code == 409
    join(api, admin, "second@example.com", "admin")
    assert admin.patch(f"/api/people/{user_id}", json={"role": "employee"}).status_code == 200
    assert admin.get("/api/people").status_code == 403


# -------------------------------------------------------------- permissions
EMPLOYEE_ROUTES = {
    ("GET", "/api/me"), ("GET", "/api/whoami"), ("POST", "/api/sign-out"),
    ("GET", "/api/documents"), ("GET", "/api/documents/{document_id}"),
    ("GET", "/api/documents/{document_id}/file"), ("GET", "/api/chunks/{chunk_id}"),
    ("POST", "/api/queries"), ("GET", "/api/queries"), ("GET", "/api/queries/{query_id}"),
    ("DELETE", "/api/queries/{query_id}"), ("POST", "/api/feedback"),
    ("POST", "/api/requests"), ("GET", "/api/requests"), ("POST", "/api/requests/seen"),
}
PUBLIC_ROUTES = {
    ("GET", "/api/workspace"), ("POST", "/api/setup"), ("POST", "/api/sign-in"),
    ("POST", "/api/links/check"), ("POST", "/api/links/accept"),
    ("POST", "/api/google/start"), ("POST", "/api/guest"), ("POST", "/api/signup"),
}


def test_every_other_route_is_admin_only(api, employee):
    """Walks the real route table, so a new admin route cannot be forgotten."""
    paths = employee.get("/openapi.json").json()["paths"]
    routes = {(m.upper(), p) for p, methods in paths.items() for m in methods if p.startswith("/api/")}
    assert EMPLOYEE_ROUTES | PUBLIC_ROUTES <= routes
    admin_only = routes - EMPLOYEE_ROUTES - PUBLIC_ROUTES
    assert len(admin_only) >= 18
    stranger = TestClient(api)
    for method, path in sorted(admin_only):
        url = path.replace("{", "").replace("}", "")
        body = {"confirm": "reset-demo"} if "reset" in path else None
        assert employee.request(method, url, json=body).status_code == 403, (method, path)
    for method, path in sorted(routes - PUBLIC_ROUTES):
        assert stranger.request(method, path).status_code == 401, (method, path)


def test_employees_do_not_see_failed_or_superseded_documents(admin, employee):
    old = b"Status: SUPERSEDED on 1 January 2026 by the new policy. Do not use.\n\n" + b"Old travel rules apply here. " * 20
    uploaded = admin.post("/api/documents", files={"file": ("old_travel.txt", old)}).json()["document"]
    assert uploaded["superseded"] is True
    assert admin.post("/api/documents", files={"file": ("tiny.txt", b"too short")}).status_code == 422
    assert admin.get("/api/documents").json()["total"] == 5
    listed = employee.get("/api/documents").json()
    assert listed["total"] == 4
    assert "injection_flags" not in listed["items"][0]
    assert employee.get(f"/api/documents/{uploaded['id']}").status_code == 404
    assert employee.get(f"/api/documents/{uploaded['id']}/file").status_code == 404


# ------------------------------------------------------------------ privacy
def test_questions_are_private_even_from_admins(admin, employee):
    asked = ask(employee, "How many weeks of parental leave do I get?")
    url = f"/api/queries/{asked['query_id']}"
    assert employee.get(url).json()["answer"] == asked["answer"]
    assert admin.get(url).status_code == 404
    assert admin.delete(url).status_code == 404
    assert admin.post("/api/feedback", json={"query_id": asked["query_id"], "rating": "thumbs_up"}).status_code == 404
    assert admin.get("/api/queries").json()["items"] == []
    assert [q["query_id"] for q in employee.get("/api/queries").json()["items"]] == [asked["query_id"]]
    assert employee.delete(url).status_code == 204
    assert employee.get("/api/queries").json()["items"] == []


def test_insights_hide_names_and_sensitive_questions(admin, employee):
    ask(employee, "Is there a company gym membership?")
    ask(employee, "is there a gym membership at the company")
    sensitive = ask(employee, "My manager is harassing me about my kayak")
    assert sensitive["sensitive"] is True
    answered = ask(employee, "How many weeks of parental leave do I get?")
    employee.post("/api/feedback", json={"query_id": answered["query_id"], "rating": "thumbs_down", "comment": "Unclear"})

    response = admin.get("/api/insights")
    body = response.json()
    assert body["questions"] == 3 and body["answered"] == 1 and body["unhelpful"] == 1
    assert [(g["count"]) for g in body["gaps"]] == [2]
    assert body["complaints"][0]["comment"] == "Unclear"
    assert len(body["series"]) == 30 and body["series"][-1] == {
        "date": datetime.now(UTC).date().isoformat(), "answered": 1, "declined": 2,
    }
    for private in ("Sam", "sam@example.com", "harass", "kayak"):
        assert private not in response.text


def test_retention_runs_without_a_restart(employee):
    old = ask(employee, "How many weeks of parental leave do I get?")
    queries = get_app().queries
    with get_app().session_factory() as db:
        db.get(QueryRecord, old["query_id"]).created_at = datetime.now(UTC) - timedelta(days=400)
        db.commit()
    queries._purged_on = (datetime.now(UTC) - timedelta(days=1)).date()
    ask(employee, "How much is the remote work stipend?")
    assert employee.get(f"/api/queries/{old['query_id']}").status_code == 404


# -------------------------------------------------------------- the HR loop
def test_request_reply_and_publish(admin, employee):
    question = "Is there a company gym membership?"
    assert ask(employee, question)["abstained"] is True
    assert employee.post("/api/requests", json={"question": question, "note": "I am training."}).status_code == 201
    assert admin.get("/api/me").json()["waiting"] == 1
    assert employee.get("/api/me").json()["waiting"] == 0

    item = admin.get("/api/inbox").json()["items"][0]
    assert item["from"] == {"name": "Sam Staff", "email": "sam@example.com"}
    replied = admin.post(
        f"/api/inbox/{item['id']}/reply",
        json={
            "reply": "Yes Sam, enjoy the training!",
            "publish": {"question": question, "answer": "Yes. We pay up to $40 a month.\nSend receipts to HR."},
        },
    )
    assert replied.status_code == 200 and replied.json()["published_document"]

    assert employee.get("/api/me").json()["unread"] == 1
    mine = employee.get("/api/requests").json()["items"][0]
    assert mine["reply"] == "Yes Sam, enjoy the training!" and mine["replied_by"] == "Ada Admin" and mine["unread"]
    employee.post("/api/requests/seen")
    assert employee.get("/api/me").json()["unread"] == 0

    # Everyone now gets the published wording, and the private reply stays private.
    answer = ask(employee, "Do we have a gym membership?")
    assert answer["abstained"] is False
    assert "$40 a month" in answer["answer"] and "receipts" in answer["answer"]
    assert "training" not in answer["answer"]
    assert answer["citations"][0]["source"] == "answer" and answer["citations"][0]["title"] == question
    assert admin.get("/api/insights").json()["gaps"] == []


def test_a_reply_is_private_unless_published(admin, employee):
    employee.post("/api/requests", json={"question": "Is there a company gym membership?"})
    item = admin.get("/api/inbox").json()["items"][0]
    admin.post(f"/api/inbox/{item['id']}/reply", json={"reply": "Yes, we pay $40 a month for a gym membership."})
    assert ask(employee, "Is there a company gym membership?")["abstained"] is True


def test_rewriting_an_answer_replaces_it(admin):
    body = {"question": "Is there a company gym membership", "answer": "We pay $40 a month."}
    first = admin.post("/api/answers", json=body).json()["document_id"]
    second = admin.post("/api/answers", json={**body, "answer": "We pay $55 a month."}).json()["document_id"]
    assert first != second
    answer = ask(admin, "Is there a company gym membership?")["answer"]
    assert "$55" in answer and "$40" not in answer
    assert admin.get("/api/documents").json()["total"] == 5


def test_dismissed_gaps_stay_dismissed(admin, employee):
    ask(employee, "Can I bring my iguana?")
    gap = admin.get("/api/insights").json()["gaps"][0]
    admin.post("/api/gaps/dismiss", json={"question": gap["question"]})
    assert admin.get("/api/insights").json()["gaps"] == []


def test_people_only_see_their_own_requests(api, admin, employee):
    employee.post("/api/requests", json={"question": "A private matter"})
    other = join(api, admin, "lee@example.com")
    assert other.get("/api/requests").json()["items"] == []
    with get_app().session_factory() as db:
        assert db.query(HrRequest).count() == 1


# ---------------------------------------------------------------- documents
def test_replacing_a_document_keeps_its_title_and_drops_the_old_text(admin):
    policy = next(d for d in admin.get("/api/documents").json()["items"] if d["title"] == "Benefits guide")
    edited = admin.patch(f"/api/documents/{policy['id']}", json={"title": "Benefits 2027", "review_on": "2020-01-01"})
    assert edited.json()["title"] == "Benefits 2027"
    assert admin.get("/api/insights").json()["review_due"][0]["title"] == "Benefits 2027"

    # A file that cannot be read must not remove the version in use.
    broken = admin.post("/api/documents", files={"file": ("new.txt", b"short")}, data={"replaces": policy["id"]})
    assert broken.status_code == 422
    assert admin.get(f"/api/documents/{policy['id']}").status_code == 200

    text = b"Pet insurance\nEvery employee can claim pet insurance of $300 per year from the company.\n" * 5
    new = admin.post("/api/documents", files={"file": ("v2.txt", text)}, data={"replaces": policy["id"]})
    assert new.json()["document"]["title"] == "Benefits 2027"
    assert admin.get(f"/api/documents/{policy['id']}").status_code == 404
    assert admin.get(f"/api/documents/{new.json()['document']['id']}").json()["passages"]


def test_quality_test_does_not_touch_or_use_customer_documents(admin):
    admin.delete("/api/samples")
    run = admin.post("/api/eval/runs", json={"configurations": ["hybrid_rerank"]})
    assert run.status_code == 202
    assert run.json()["configurations"][0]["recall@5"] > 0.9
    assert admin.get("/api/documents").json()["total"] == 0
    assert len(admin.get(f"/api/eval/runs/{run.json()['id']}/cases").json()["items"]) > 10


def test_reset_is_not_available_to_signed_in_admins(admin):
    assert admin.post("/api/admin/reset-demo", json={"confirm": "reset-demo"}).status_code == 403


# -------------------------------------------------------------- public demo
def test_guests_are_off_unless_turned_on(api, admin):
    assert TestClient(api).post("/api/guest").status_code == 404
    assert admin.get("/api/workspace").json()["guest_access"] is False


def test_a_guest_asks_as_an_employee_and_stays_out_of_hr_lists(tmp_path):
    api = create_app(Settings(data_dir=tmp_path / "data", qdrant_url="http://127.0.0.1:1", guest_access=True))
    visitor = TestClient(api)
    assert visitor.get("/api/workspace").json()["guest_access"] is False  # nothing to try before setup
    assert visitor.post("/api/guest").status_code == 409

    admin = TestClient(api)
    assert admin.post("/api/setup", json={**OWNER, "samples": True}).status_code == 201
    assert visitor.get("/api/workspace").json()["guest_access"] is True
    assert visitor.post("/api/guest").status_code == 200
    me = visitor.get("/api/me").json()["user"]
    assert me["role"] == "employee" and me["email"].endswith("@guest.invalid")
    ask(visitor, "How much notice do I give for annual leave?")
    assert visitor.post("/api/people", json={"emails": ["x@example.com"], "role": "admin"}).status_code == 403

    other = TestClient(api)
    other.post("/api/guest")
    assert other.get("/api/queries").json()["items"] == []  # each visitor has their own history
    assert len(visitor.get("/api/queries").json()["items"]) == 1
    emails = [person["email"] for person in admin.get("/api/people").json()["items"]]
    assert emails == ["ada@example.com"]


def test_employees_sign_up_only_on_a_public_demo(api, admin, tmp_path):
    body = {"name": "Eve", "email": "eve@example.com", "password": PASSWORD}
    assert TestClient(api).post("/api/signup", json=body).status_code == 403

    demo = create_app(Settings(data_dir=tmp_path / "demo", qdrant_url="http://127.0.0.1:1", guest_access=True))
    owner = TestClient(demo)
    assert owner.post("/api/setup", json={**OWNER, "samples": True}).status_code == 201
    newcomer = TestClient(demo)
    assert newcomer.post("/api/signup", json={**body, "password": "short"}).status_code == 422
    assert newcomer.post("/api/signup", json=body).status_code == 201
    assert newcomer.get("/api/me").json()["user"] == {**newcomer.get("/api/me").json()["user"], "role": "employee", "name": "Eve"}
    assert TestClient(demo).post("/api/signup", json=body).status_code == 409
    assert TestClient(demo).post("/api/sign-in", json={"email": "eve@example.com", "password": PASSWORD}).status_code == 200
