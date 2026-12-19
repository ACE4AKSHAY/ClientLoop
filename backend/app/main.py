from collections import defaultdict, deque
from contextlib import asynccontextmanager
from threading import Lock
from time import monotonic

import psycopg
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import HttpUrl

from app.api.v1.router import router
from app.core.config import cfg
from app.repositories.db import pool
from app.security.auth import login, logout, work_scope
from app.security.limits import BodyLimit, client_ip
from app.services.providers import storage_ready


def check_hosted_settings():
    if cfg.app_mode != "supabase":
        return
    try:
        origin = HttpUrl(cfg.allowed_origin)
        valid = (
            origin.scheme == "https"
            and origin.username is None
            and origin.password is None
            and origin.path == "/"
            and "*" not in cfg.allowed_origin
            and str(origin) == cfg.allowed_origin + "/"
        )
    except ValueError:
        valid = False
    if not valid:
        raise RuntimeError("Set ALLOWED_ORIGIN to the frontend HTTPS origin without a final slash.")
    if cfg.signup_enabled and not storage_ready():
        raise RuntimeError("Personal signup requires a valid WORKSPACE_ENCRYPTION_KEY.")


def check_schema(db):
    # Resolve columns and grants without fetching any workspace records.
    try:
        db.execute("select personal_owner from clientloop.organizations limit 0")
        db.execute("select may_be_remote from clientloop.memories limit 0")
        db.execute("select ciphertext from clientloop.provider_credentials limit 0")
    except (psycopg.errors.UndefinedTable, psycopg.errors.UndefinedColumn) as exc:
        raise RuntimeError("Apply pending ClientLoop migrations. See docs/deployment.md.") from exc


@asynccontextmanager
async def lifespan(app):
    check_hosted_settings()
    with pool:
        with pool.connection() as db:
            role = db.execute(
                "select current_user as name,rolsuper,rolbypassrls from pg_roles where rolname=current_user"
            ).fetchone()
            if role["name"] != "clientloop_app" or role["rolsuper"] or role["rolbypassrls"]:
                raise RuntimeError("Use the restricted clientloop_app database role.")
            check_schema(db)
        yield


app = FastAPI(title="ClientLoop", version="1.0", lifespan=lifespan)
app.add_middleware(BodyLimit)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[cfg.allowed_origin],
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)
hits = defaultdict(deque)
lock = Lock()


@app.middleware("http")
async def limits(request: Request, call_next):
    path = request.url.path
    login_path = path.endswith("/login")
    with lock:
        now = monotonic()
        key = (client_ip(request), login_path)
        if len(hits) >= 4096 and key not in hits:
            stale = [k for k, v in hits.items() if not v or now - v[-1] > 60]
            for k in stale:
                del hits[k]
            if len(hits) >= 4096:
                return JSONResponse({"detail": "Try again in a minute."}, 429)
        bucket = hits[key]
        while bucket and now - bucket[0] > 60:
            bucket.popleft()
        if len(bucket) >= (10 if login_path else 500):
            return JSONResponse({"detail": "Try again in a minute."}, 429)
        bucket.append(now)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    if request.url.path.startswith("/api/v1/integrations/keys/"):
        return JSONResponse({"detail": "Check the provider and API key."}, 422)
    return JSONResponse(
        {"detail": "Check " + ", ".join(str(e["loc"][-1]) for e in exc.errors()) + "."}, 422
    )


@app.exception_handler(psycopg.IntegrityError)
async def conflict(request, exc):
    return JSONResponse({"detail": "Duplicate or invalid workspace reference."}, 409)


@app.get("/health")
def health():
    with pool.connection() as db:
        db.execute("select 1")
    return {"status": "ok"}


@app.get("/api/v1/config")
def config():
    github = cfg.app_mode == "supabase" or cfg.signup_enabled
    return {
        "mode": cfg.app_mode,
        "github_signup": cfg.signup_enabled,
        "url": cfg.supabase_url if github else None,
        "key": cfg.supabase_publishable_key if github else None,
    }


app.post("/api/v1/login")(login)
app.post("/api/v1/logout")(logout)


@app.get("/api/v1/me")
def me(state=work_scope):
    return state[1]


app.include_router(router, prefix="/api/v1")
