from collections import defaultdict, deque
from contextlib import asynccontextmanager
from threading import Lock
from time import monotonic

import psycopg
from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.router import router
from app.core.config import cfg
from app.repositories.db import pool
from app.security.auth import login, logout, workspace


@asynccontextmanager
async def lifespan(app):
    pool.open()
    with pool.connection() as db:
        role = db.execute(
            "select current_user as name,rolsuper,rolbypassrls from pg_roles where rolname=current_user"
        ).fetchone()
        if role["name"] != "clientloop_app" or role["rolsuper"] or role["rolbypassrls"]:
            raise RuntimeError("Use the restricted clientloop_app database role.")
    yield
    pool.close()


app = FastAPI(title="ClientLoop", version="1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[cfg.allowed_origin],
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)
hits = defaultdict(deque)
lock = Lock()


@app.middleware("http")
async def limits(request: Request, call_next):
    path = request.url.path
    if int(request.headers.get("content-length") or 0) > 100_000:
        return JSONResponse({"detail": "Payload too large."}, 413)
    login_path = path.endswith("/login")
    with lock:
        now = monotonic()
        key = (request.client.host if request.client else "", login_path)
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
    return {
        "mode": cfg.app_mode,
        "url": cfg.supabase_url if cfg.app_mode == "supabase" else None,
        "key": cfg.supabase_publishable_key if cfg.app_mode == "supabase" else None,
    }


app.post("/api/v1/login")(login)
app.post("/api/v1/logout")(logout)


@app.get("/api/v1/me")
def me(state=Depends(workspace)):
    return state[1]


app.include_router(router, prefix="/api/v1")
