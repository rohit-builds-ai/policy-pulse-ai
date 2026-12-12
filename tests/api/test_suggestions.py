"""Suggested questions on the Ask page follow the policies that are uploaded now."""

import pytest
from fastapi.testclient import TestClient

from policy_ai.api.main import create_app
from policy_ai.app import get_app
from policy_ai.core.config import Settings
from policy_ai.workspace.suggestions import MAX_CHECKS, candidates, pick

LEAVE = b"""Leave Policy
1. ANNUAL LEAVE
1.1 Employees receive 24 days of annual leave each year.
2. PROBATION
2.1 The probation period is six months from the start date.
2.2 During probation, your manager meets you every month to talk about how the role is going.
3. ABOUT THIS POLICY
3.1 This policy applies to everyone employed by the company, in every office and country.
"""

CONDUCT = b"""Code of Conduct
1. GIFTS AND HOSPITALITY
1.1 As a general rule, we may accept gifts or hospitality from a supplier only if the gift has modest value.
1.2 Gifts of cash are never appropriate.
2. MEDIA
2.1 Only authorised personnel in the company are permitted to speak to the media.
3. ABOUT THIS CODE
3.1 This code applies to everyone employed by the company, in every office and country.
3.2 Read it once a year, and ask your manager when something in it is unclear.
"""


def test_only_topics_the_text_mentions_most_mentioned_first():
    text = "probation ... gifts ... gifts and hospitality ... gift"
    assert candidates(text) == ["Can I accept a gift from a supplier?", "How long is the probation period?"]
    assert candidates("Nothing about people at all.") == []


def test_a_topic_is_offered_only_if_it_gets_an_answer():
    text = "annual leave, probation, gifts, overtime"
    asked: list[str] = []

    def answers(question: str) -> bool:
        asked.append(question)
        return "leave" in question or "gift" in question

    assert pick(text, answers) == ["How many days of annual leave do I get?", "Can I accept a gift from a supplier?"]
    assert len(asked) <= MAX_CHECKS


@pytest.fixture
def admin(tmp_path):
    client = TestClient(create_app(Settings(data_dir=tmp_path / "data", qdrant_url="http://127.0.0.1:1", llm_provider="mock")))
    body = {"email": "hr@example.com", "password": "a long enough password", "company": "Example"}
    assert client.post("/api/setup", json=body).status_code == 201
    return client


def upload(client, name: str, data: bytes, replaces: str | None = None) -> str:
    form = {"replaces": replaces} if replaces else None
    response = client.post("/api/documents", files={"file": (name, data, "text/plain")}, data=form)
    assert response.status_code == 201, response.text
    get_app().suggestions.wait()
    return response.json()["document"]["id"]


def shown(client) -> list[str]:
    return client.get("/api/me").json()["workspace"]["suggestions"]


def test_questions_change_with_the_policies(admin):
    assert shown(admin) == []
    leave = upload(admin, "leave.txt", LEAVE)
    assert shown(admin) == ["How long is the probation period?", "How many days of annual leave do I get?"]

    conduct = upload(admin, "conduct.txt", CONDUCT, replaces=leave)
    questions = shown(admin)
    assert "Can I accept a gift from a supplier?" in questions and "Who can speak to the media?" in questions
    assert not any("leave" in q or "probation" in q for q in questions)  # nothing about the old policy

    assert admin.delete(f"/api/documents/{conduct}").status_code == 204
    get_app().suggestions.wait()
    assert shown(admin) == []


def test_questions_hr_writes_are_kept_until_cleared(admin):
    own = {"name": "Example", "hr_contact": "", "suggestions": ["Where is the handbook?"]}
    workspace = admin.put("/api/workspace", json=own).json()
    assert workspace["suggestions"] == ["Where is the handbook?"] and workspace["suggestions_own"] is True

    upload(admin, "leave.txt", LEAVE)
    assert shown(admin) == ["Where is the handbook?"]
    # Saving other settings with the same questions keeps them HR's own.
    assert admin.put("/api/workspace", json={**own, "name": "Example Ltd"}).json()["suggestions_own"] is True

    cleared = admin.put("/api/workspace", json={**own, "suggestions": []}).json()
    assert cleared["suggestions_own"] is False
    assert cleared["suggestions"] == ["How long is the probation period?", "How many days of annual leave do I get?"]


def test_samples_bring_their_own_questions_and_take_them_away(tmp_path):
    client = TestClient(create_app(Settings(data_dir=tmp_path / "data", qdrant_url="http://127.0.0.1:1", llm_provider="mock")))
    body = {"email": "hr@example.com", "password": "a long enough password", "samples": True}
    assert client.post("/api/setup", json=body).status_code == 201
    assert len(shown(client)) == 4
    assert client.delete("/api/samples").status_code == 200
    get_app().suggestions.wait()
    assert shown(client) == []
