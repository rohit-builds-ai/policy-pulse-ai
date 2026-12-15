"""Google sign-in: one route starts it, and Google sends the browser back to the other."""
from __future__ import annotations

from typing import Literal
from urllib.parse import quote

from fastapi import APIRouter, Request, Response
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field

from policy_ai.api.account_routes import check_setup_code
from policy_ai.api.deps import Service, fail, set_session
from policy_ai.app import App
from policy_ai.core.logging import get_logger
from policy_ai.workspace.accounts import AccountError
from policy_ai.workspace.assistant import company_from_email
from policy_ai.workspace.google import FLOW_SECONDS, Flow, GoogleError, GoogleIdentity

logger = get_logger("policy_ai.api.google")
public = APIRouter(prefix="/api/google")
FLOW_COOKIE = "pp_google"


class StartIn(BaseModel):
    # hr-sign-in lands on /admin; signup makes an employee account (public demo only).
    intent: Literal["sign-in", "hr-sign-in", "setup", "join", "signup"] = "sign-in"
    setup_code: str = Field(default="", max_length=200)
    token: str = Field(default="", max_length=200)


@public.post("/start")
def start(payload: StartIn, request: Request, response: Response, app: Service):
    """A POST, so another site cannot start a sign-in. The page then opens the address returned."""
    if not app.settings.google_enabled:
        raise fail(404, "google_off", "Google sign-in is not set up on this server.")
    # Google returns to PUBLIC_URL. From any other address the cookie would be missing there.
    origin = request.headers.get("origin")
    if origin and origin.rstrip("/").lower() != app.settings.public_url.lower():
        raise fail(409, "wrong_address", f"Open {app.settings.public_url} to continue with Google.")
    secret = hint = ""
    if payload.intent == "signup" and not app.settings.guest_access:
        raise fail(403, "invite_only", "Ask HR for an invitation to join.")
    if payload.intent == "setup":
        check_setup_code(app, payload.setup_code)
        secret = payload.setup_code
    elif payload.intent == "join":
        hint, secret = app.accounts.link_owner(payload.token).email, payload.token
    flow = Flow.new(payload.intent, secret)
    try:
        url = app.google.authorization_url(flow, hint)
    except GoogleError:
        raise fail(503, "google_unavailable", "Google isn’t responding. Try again, or use your password.") from None
    response.set_cookie(
        FLOW_COOKIE,
        flow.pack(),
        max_age=FLOW_SECONDS,
        httponly=True,
        samesite="lax",  # sent when Google navigates back, not on requests made by other sites
        secure=app.settings.public_url.startswith("https://"),
        path="/api/google",
    )
    response.headers["Cache-Control"] = "no-store"
    return {"url": url}


@public.get("/callback", include_in_schema=False)
def callback(request: Request, app: Service, state: str = "", code: str = "", error: str = ""):
    """Always ends in a redirect to our own address, with a fixed code if something went wrong."""
    flow = Flow.unpack(request.cookies.get(FLOW_COOKIE, ""))
    home = app.settings.public_url
    # HR's flows return to the HR area, everyone else's to the employee area.
    area = "/admin" if flow and flow.intent in {"setup", "hr-sign-in"} else "/"
    try:
        if not app.settings.google_enabled:
            raise GoogleError("failed", "not configured")
        if flow is None or not flow.matches(state):
            raise GoogleError("expired")
        if error or not code:
            raise GoogleError("cancelled" if error == "access_denied" else "failed", "returned without a code")
        token = _enter(app, flow, app.google.identify(code, flow))
    except (GoogleError, AccountError) as exc:
        logger.info("google_sign_in_refused", extra={"code": exc.code, "detail": getattr(exc, "detail", "")})
        place = f"#join/{quote(flow.secret, safe='')}" if flow and flow.matches(state) and flow.intent == "join" else ""
        response = RedirectResponse(f"{home}{area}?google={quote(exc.code, safe='')}{place}", status_code=303)
    else:
        response = RedirectResponse(f"{home}{area}" if area == "/admin" else f"{home}/#ask", status_code=303)
        set_session(request, response, token)
    response.delete_cookie(FLOW_COOKIE, path="/api/google")  # one attempt, one use
    response.headers["Cache-Control"] = "no-store"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


def _enter(app: App, flow: Flow, identity: GoogleIdentity) -> str:
    if flow.intent == "setup":
        # The cookie belongs to the visitor, so nothing in it is taken on trust.
        check_setup_code(app, flow.secret)
        company = company_from_email(identity.email) or "Your company"
        user, token = app.accounts.create_workspace(company, identity.name, identity.email, google_sub=identity.sub)
        app.assistant.begin(user)
        return token
    if app.accounts.workspace() is None:
        raise GoogleError("not_set_up")
    return app.accounts.google_sign_in(
        identity,
        link=flow.secret if flow.intent == "join" else None,
        signup_domain=app.settings.google_signup_domain,
        open_signup=flow.intent == "signup" and app.settings.guest_access,
    )
