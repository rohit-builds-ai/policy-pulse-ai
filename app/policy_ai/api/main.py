"""The Policy Pulse API: authentication, limits, health checks and the routers."""
from __future__ import annotations

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import select

from policy_ai.api import (
    account_routes,
    assistant_routes,
    document_routes,
    evaluation_routes,
    google_routes,
    question_routes,
)
from policy_ai.api.deps import SESSION_COOKIE, Service, Someone, fail, require_admin
from policy_ai.api.security import AuthResolver, RateLimiter
from policy_ai.app import configure_app, get_app
from policy_ai.core.config import Settings, get_settings
from policy_ai.core.logging import get_logger
from policy_ai.demo.seed import seed_docs, seed_if_empty
from policy_ai.workspace.accounts import AccountError, Principal

logger = get_logger("policy_ai.api")
settings = get_settings()
_auth_resolver = AuthResolver(settings.access_token, settings.api_keys)
_rate_limiter = RateLimiter(settings.rate_limit_per_minute)

PUBLIC_PATHS = {
    "/health",
    "/health/live",
    "/health/ready",
    "/version",
    "/openapi.json",
    "/docs",
    "/docs/oauth2-redirect",
    "/api/setup",
    "/api/sign-in",
    "/api/guest",
    "/api/signup",
    "/api/links/check",
    "/api/links/accept",
    "/api/google/start",
    "/api/google/callback",
}
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
# Multipart framing allowed on top of MAX_UPLOAD_MB, and the cap for everything else.
_UPLOAD_OVERHEAD = 64 * 1024
_MAX_JSON_BODY = 256 * 1024


def create_app(settings_override: Settings | None = None) -> FastAPI:
    """Return the API, rebuilt for ``settings_override`` when given (tests, scripts)."""
    global settings, _auth_resolver, _rate_limiter
    if settings_override is not None:
        settings = settings_override
        configure_app(settings)
        _auth_resolver = AuthResolver(settings.access_token, settings.api_keys)
        _rate_limiter = RateLimiter(settings.rate_limit_per_minute)
        account_routes.failed_sign_ins.clear()
        account_routes.failed_setup_codes.clear()
        return app
    state = get_app()  # a broken configuration must stop startup, not be swallowed
    if settings.demo_mode and settings.auto_seed_demo:
        try:
            seed_if_empty(state)
        except Exception as exc:  # noqa: BLE001 - serve an empty index rather than crash
            logger.warning("demo_auto_seed_failed", extra={"error": type(exc).__name__})
    return app


app = FastAPI(
    title="Policy Pulse API",
    version=settings.version,
    description="Answers HR policy questions from approved documents, with sources.",
)


def _error(status: int, code: str, message: str, headers: dict[str, str] | None = None) -> JSONResponse:
    return JSONResponse(status_code=status, content={"error": {"code": code, "message": message}}, headers=headers)


async def _authenticate(request: Request) -> Principal | None:
    """A bearer token from the server's configuration, or a person's session cookie."""
    header = request.headers.get("authorization", "")
    if header:
        identity = _auth_resolver.resolve(header.removeprefix("Bearer ").strip())
        return Principal(name=identity, role="admin") if identity else None
    cookie = request.cookies.get(SESSION_COOKIE)
    return await run_in_threadpool(get_app().accounts.resolve, cookie) if cookie else None


@app.middleware("http")
async def guard(request: Request, call_next):
    path, method = request.url.path, request.method

    # Reject oversized bodies from the declared length, before they are parsed or
    # spooled to disk. The upload handler re-checks the bytes it reads.
    upload = path == "/api/documents"
    limit = settings.max_upload_mb * 1024 * 1024 + _UPLOAD_OVERHEAD if upload else _MAX_JSON_BODY
    declared = request.headers.get("content-length", "")
    if declared.isdigit() and int(declared) > limit:
        if upload:
            return _error(413, "file_too_large", f"File is too large. The limit is {settings.max_upload_mb} MB.")
        return _error(413, "too_large", "That is too much text to send at once.")

    if method == "OPTIONS":  # CORS preflight
        return await call_next(request)

    # Another website must not be able to act with someone's session.
    site = request.headers.get("sec-fetch-site", "same-origin")
    if method not in SAFE_METHODS and "authorization" not in request.headers and site not in {"same-origin", "none"}:
        return _error(403, "cross_site", "This request came from another website.")

    if path in PUBLIC_PATHS or (path == "/api/workspace" and method == "GET"):
        return await call_next(request)

    principal = await _authenticate(request)
    if principal is None:
        return _error(401, "unauthorized", "Please sign in.")
    allowed, retry_after = _rate_limiter.hit(principal.user_id or principal.name)
    if not allowed:
        return _error(429, "rate_limited", "Too many requests. Wait a moment.", {"Retry-After": str(retry_after)})

    request.state.principal = principal
    response = await call_next(request)
    response.headers["X-User-Id"] = principal.user_id or principal.name
    response.headers.setdefault("Cache-Control", "no-store")
    return response


# Added last so it wraps the guard: rejections need CORS headers too, or browsers
# report them as network failures.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(AccountError)
async def account_error(_request: Request, exc: AccountError):
    return _error(exc.status, exc.code, exc.message)


@app.exception_handler(HTTPException)
async def http_error(_request: Request, exc: HTTPException):
    detail = exc.detail
    body = detail if isinstance(detail, dict) and "error" in detail else {"error": {"code": "http_error", "message": str(detail)}}
    return JSONResponse(status_code=exc.status_code, content=body, headers=exc.headers)


@app.exception_handler(RequestValidationError)
async def validation_error(_request: Request, exc: RequestValidationError):
    first = exc.errors()[0] if exc.errors() else {}
    field = ".".join(str(part) for part in first.get("loc", ())[1:])
    message = f"{field}: {first.get('msg', 'invalid value')}" if field else "The request is invalid."
    return _error(422, "invalid_request", message)


# ------------------------------------------------------------------- health
@app.get("/health")
@app.get("/health/ready")
def health(service: Service):
    db_ok = True
    try:
        with service.session_factory() as session:
            session.execute(select(1))
    except Exception:  # noqa: BLE001
        db_ok = False
    return {
        "status": "ok" if db_ok else "degraded",
        "checks": {
            "db": "ok" if db_ok else "unavailable",
            "vector_store": getattr(service.vector_store, "name", "unknown"),
            "embedding": settings.embedding_model,
            "llm": settings.llm_provider,
        },
        "version": settings.version,
        "demo_mode": settings.demo_mode,
    }


@app.get("/health/live")
def live():
    return {"status": "live"}


@app.get("/version")
def version():
    return {"app": settings.app_name, "version": settings.version}


@app.get("/api/whoami")
def whoami(principal: Someone):
    return {
        "identity": principal.name,
        "role": principal.role,
        "rate_limit_per_minute": settings.rate_limit_per_minute,
        "multi_key_auth": bool(settings.api_keys),
    }


# ------------------------------------------------------------------ operator
@app.get("/api/stats", dependencies=[Depends(require_admin)])
def stats(service: Service):
    return {
        **service.index_stats(),
        **service.queries.stats(),
        "embedding_backend": settings.embedding_model,
        "embedding_provider": settings.embedding_provider,
        "llm_provider": settings.llm_provider,
        "llm_model": settings.llm_model,
        "rerank_enabled": settings.rerank_enabled,
        "retention_days": settings.retention_days,
        "max_upload_mb": settings.max_upload_mb,
        "rate_limit_per_minute": settings.rate_limit_per_minute,
        "api_tokens": bool(settings.api_keys or settings.access_token),
        "version": settings.version,
    }


class ResetIn(BaseModel):
    confirm: str


@app.post("/api/admin/reset-demo")
def reset_demo(payload: ResetIn, service: Service, principal: Someone):
    """Test support: wipe documents and questions, then load the evaluation documents.

    Needs a server API token, so nobody can wipe a workspace from a signed-in browser.
    """
    if not settings.demo_mode or principal.user_id is not None:
        raise fail(403, "demo_only", "Reset needs demo mode and an API token.")
    if payload.confirm != "reset-demo":
        raise fail(422, "invalid_confirmation", "Send confirm='reset-demo' to reset.")
    service.ingestion.reset_index()
    service.queries.clear_history()
    seed_docs(service)
    return {"status": "reset", "stats": service.index_stats()}


app.include_router(assistant_routes.admin)
for module in (account_routes, document_routes, question_routes):
    app.include_router(module.signed_in)
    app.include_router(module.admin)
app.include_router(account_routes.public)
app.include_router(google_routes.public)
app.include_router(evaluation_routes.admin)
