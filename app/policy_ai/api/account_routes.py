"""Setup, sign-in, invitations and people."""
from __future__ import annotations

import hmac
from typing import Any, Literal

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field

from policy_ai.api.deps import SESSION_COOKIE, Service, Someone, fail, require_admin, set_session
from policy_ai.api.security import RateLimiter
from policy_ai.app import App
from policy_ai.db.models import User, Workspace
from policy_ai.demo.seed import add_starter_documents
from policy_ai.workspace.accounts import AccountError, clean_email, name_from_email
from policy_ai.workspace.assistant import company_from_email

public = APIRouter(prefix="/api")  # reachable without signing in
signed_in = APIRouter(prefix="/api")
admin = APIRouter(prefix="/api", dependencies=[Depends(require_admin)])

# Wrong passwords per email address, so one account cannot be guessed quickly.
failed_sign_ins = RateLimiter(limit=10, window_seconds=900)
failed_setup_codes = RateLimiter(limit=10, window_seconds=900)
guest_starts = RateLimiter(limit=20, window_seconds=3600)

Name = Field(min_length=1, max_length=120, pattern=r"\S")
Password = Field(min_length=1, max_length=200)
Role = Literal["admin", "employee"]


class SetupIn(BaseModel):
    email: str = Field(max_length=254)
    password: str = Password
    # The setup assistant works these out when they are left blank.
    company: str = Field(default="", max_length=120)
    name: str = Field(default="", max_length=120)
    samples: bool = False
    setup_code: str = Field(default="", max_length=200)


class SignInIn(BaseModel):
    email: str = Field(max_length=254)
    password: str = Password


class AcceptIn(BaseModel):
    token: str = Field(max_length=200)
    name: str = Name
    password: str = Password


class LinkIn(BaseModel):
    token: str = Field(max_length=200)


class InviteIn(BaseModel):
    emails: list[str] = Field(min_length=1, max_length=500)
    role: Role = "employee"


class PersonIn(BaseModel):
    role: Role | None = None
    active: bool | None = None


class WorkspaceIn(BaseModel):
    name: str = Name
    hr_contact: str = Field(default="", max_length=254)
    suggestions: list[str] = Field(default_factory=list, max_length=6)


def _workspace_view(workspace: Workspace | None) -> dict[str, Any] | None:
    if workspace is None:
        return None
    return {
        "name": workspace.name,
        "hr_contact": workspace.hr_contact,
        "suggestions": workspace.suggestions or [],
        "suggestions_own": bool(workspace.suggestions_pinned),
    }


def _person_view(user: User) -> dict[str, Any]:
    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "role": user.role,
        "active": user.active,
        "joined": user.joined,
        "google": user.google_sub is not None,
    }


def check_setup_code(app: App, given: str) -> None:
    expected = app.settings.setup_code
    if not expected:
        return
    if failed_setup_codes.blocked_for("setup"):
        raise AccountError("too_many_attempts", "Too many wrong codes. Try again in 15 minutes.", 429)
    if not hmac.compare_digest(given.strip().encode(), expected.encode()):
        failed_setup_codes.hit("setup")
        raise AccountError("wrong_setup_code", "That setup code is not right. It is the SETUP_CODE value on the server.", 403)


# ------------------------------------------------------------------- public
@public.get("/workspace")
def workspace_status(app: Service):
    workspace = app.accounts.workspace()
    return {
        "set_up": workspace is not None,
        "name": workspace.name if workspace else None,
        "setup_code_required": workspace is None and bool(app.settings.setup_code),
        "google": app.settings.google_enabled,
        "guest_access": app.settings.guest_access and workspace is not None,
        # The site is a public demo, so "/" shows the landing page, even before setup.
        "public_demo": app.settings.guest_access,
    }


class SignUpIn(BaseModel):
    name: str = Field(default="", max_length=120)
    email: str = Field(min_length=3, max_length=254)
    password: str = Password


@public.post("/signup", status_code=201)
def sign_up(payload: SignUpIn, request: Request, response: Response, app: Service):
    """Employees of a public demo make their own account. A company invites people instead."""
    if not app.settings.guest_access:
        raise fail(403, "invite_only", "Ask HR for an invitation to join.")
    if app.accounts.workspace() is None:
        raise fail(409, "not_set_up", "HR has not set up this workspace yet.")
    address = (request.headers.get("x-forwarded-for") or (request.client.host if request.client else "")).split(",")[0].strip()
    allowed, _ = guest_starts.hit(address or "unknown")
    if not allowed:
        raise fail(429, "too_many_attempts", "Too many new accounts from here. Try again later.")
    set_session(request, response, app.accounts.sign_up(payload.name, payload.email, payload.password))
    return {"ok": True}


@public.post("/guest")
def start_guest(request: Request, response: Response, app: Service):
    """Let a visitor of a public demo in as a guest employee."""
    if not app.settings.guest_access:
        raise fail(404, "not_found", "Not found.")
    if app.accounts.workspace() is None:
        raise fail(409, "not_set_up", "HR has not set up this workspace yet.")
    address = (request.headers.get("x-forwarded-for") or (request.client.host if request.client else "")).split(",")[0].strip()
    allowed, _ = guest_starts.hit(address or "unknown")
    if not allowed:
        raise fail(429, "too_many_attempts", "Too many new guests from here. Try again later.")
    set_session(request, response, app.accounts.start_guest())
    return {"ok": True}


@public.post("/setup", status_code=201)
def set_up(payload: SetupIn, request: Request, response: Response, app: Service):
    check_setup_code(app, payload.setup_code)
    email = clean_email(payload.email)
    company = payload.company.strip() or company_from_email(email) or "Your company"
    user, token = app.accounts.create_workspace(company, payload.name.strip() or name_from_email(email), email, payload.password)
    if payload.samples:
        add_starter_documents(app)
        app.suggestions.refresh()
    app.assistant.begin(user, payload.company)
    set_session(request, response, token)
    return {"ok": True}


@public.post("/sign-in")
def sign_in(payload: SignInIn, request: Request, response: Response, app: Service):
    key = payload.email.strip().lower()
    wait = failed_sign_ins.blocked_for(key)
    if wait:
        raise fail(429, "too_many_attempts", f"Too many attempts. Try again in {max(1, round(wait / 60))} minutes.")
    try:
        _, token = app.accounts.sign_in(payload.email, payload.password)
    except AccountError:
        failed_sign_ins.hit(key)
        raise
    failed_sign_ins.forget(key)
    set_session(request, response, token)
    return {"ok": True}


@public.post("/links/check")
def check_link(payload: LinkIn, app: Service):
    user = app.accounts.link_owner(payload.token)
    return {"name": user.name, "email": user.email, "joined": user.joined}


@public.post("/links/accept")
def accept_link(payload: AcceptIn, request: Request, response: Response, app: Service):
    user, token = app.accounts.accept(payload.token, payload.name, payload.password)
    failed_sign_ins.forget(user.email)
    set_session(request, response, token)
    return {"ok": True}


# ---------------------------------------------------------------- signed in
@signed_in.get("/me")
def me(principal: Someone, app: Service):
    counts = app.knowledge.counts(principal.user_id)
    return {
        "user": {
            "id": principal.user_id,
            "name": principal.name,
            "email": principal.email,
            "role": principal.role,
        },
        "workspace": _workspace_view(app.accounts.workspace()),
        "setup": app.assistant.status_for(principal.user_id) if principal.is_admin else None,
        "unread": counts["unread"],
        "waiting": counts["waiting"] if principal.is_admin else 0,
        "retention_days": app.settings.retention_days,
        "max_upload_mb": app.settings.max_upload_mb,
        "max_query_chars": app.settings.max_query_chars,
        "google": app.settings.google_enabled,
    }


@signed_in.post("/sign-out")
def sign_out(request: Request, response: Response, app: Service):
    app.accounts.sign_out(request.cookies.get(SESSION_COOKIE, ""))
    response.delete_cookie(SESSION_COOKIE, path="/")
    return {"ok": True}


# -------------------------------------------------------------------- admin
@admin.put("/workspace")
def update_workspace(payload: WorkspaceIn, app: Service):
    contact = clean_email(payload.hr_contact) if payload.hr_contact.strip() else ""
    suggestions = [s[:200] for s in payload.suggestions]
    workspace = app.accounts.update_workspace(payload.name, contact, suggestions)
    if not workspace.suggestions_pinned:
        app.suggestions.refresh()  # cleared: pick from the documents again, before answering
        workspace = app.accounts.workspace()
    return _workspace_view(workspace)


@admin.get("/people")
def people(app: Service):
    return {"items": [_person_view(user) for user in app.accounts.people()]}


@admin.post("/people", status_code=201)
def invite(payload: InviteIn, app: Service):
    """Returns one-time links for HR to send. The app does not send email."""
    invited = app.accounts.invite(payload.emails, payload.role)
    return {"items": [{**_person_view(user), "token": token} for user, token in invited]}


@admin.post("/people/{user_id}/link")
def new_link(user_id: str, app: Service):
    user, token = app.accounts.new_link(user_id)
    return {**_person_view(user), "token": token}


@admin.patch("/people/{user_id}")
def update_person(user_id: str, payload: PersonIn, app: Service):
    return _person_view(app.accounts.update(user_id, payload.role, payload.active))
