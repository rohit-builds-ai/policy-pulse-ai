"""The setup assistant. Every reply is the whole state, so the page never has to guess."""
from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from policy_ai.api.account_routes import InviteIn, Name, invite
from policy_ai.api.deps import Service, fail, require_admin, require_person
from policy_ai.demo.seed import add_starter_documents
from policy_ai.workspace.accounts import Principal, clean_email


def require_owner(app: Service, person: Principal = Depends(require_person)) -> None:
    """Setup belongs to the admin who started it."""
    if app.assistant.status_for(person.user_id) is None:
        raise fail(404, "no_setup", "There is no setup in progress.")


admin = APIRouter(prefix="/api/assistant", dependencies=[Depends(require_admin), Depends(require_owner)])


class PlanIn(BaseModel):
    name: str = Name
    company: str = Name
    hr_contact: str = Field(max_length=254)
    reminders: bool = True


class AnswerIn(BaseModel):
    question: str = Field(max_length=200)
    answer: str = Field(min_length=1, max_length=4000, pattern=r"\S")


class MessageIn(BaseModel):
    text: str = Field(min_length=1, max_length=4000, pattern=r"\S")


class StatusIn(BaseModel):
    status: Literal["active", "paused", "done"]


@admin.get("")
def state(app: Service):
    return app.assistant.view()


@admin.post("/step")
def step(app: Service):
    return app.assistant.step()


@admin.post("/samples")
def use_samples(app: Service):
    add_starter_documents(app)
    return app.assistant.view()


@admin.post("/plan")
def approve(payload: PlanIn, app: Service):
    return app.assistant.approve(payload.name, payload.company, clean_email(payload.hr_contact), payload.reminders)


@admin.post("/answer")
def answer(payload: AnswerIn, app: Service):
    return app.assistant.answer(payload.question, payload.answer)


@admin.post("/invite", status_code=201)
def make_links(payload: InviteIn, app: Service):
    links = invite(payload, app)["items"]
    return {"links": links, "state": app.assistant.invited(len(links))}


@admin.post("/message")
def message(payload: MessageIn, app: Service):
    return app.assistant.say(payload.text)


@admin.post("/skip")
def skip(app: Service):
    return app.assistant.skip()


@admin.put("/status")
def set_status(payload: StatusIn, app: Service):
    app.assistant.set_status(payload.status)
    return {"ok": True}
