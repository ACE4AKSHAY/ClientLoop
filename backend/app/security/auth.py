import secrets
import time
from datetime import UTC, datetime
from threading import Lock
from uuid import UUID

import httpx
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

from app.core.config import cfg
from app.repositories.db import session

LOCAL_SUBJECT = UUID("10000000-0000-4000-8000-000000000001")
_sessions = {}
_lock = Lock()
bearer = HTTPBearer(auto_error=False)


class Login(BaseModel):
    password: str = Field(min_length=1, max_length=512)


def login(payload: Login):
    if cfg.app_mode != "local":
        raise HTTPException(404)
    if len(cfg.local_password) < 16 or not secrets.compare_digest(
        payload.password.encode(), cfg.local_password.encode()
    ):
        raise HTTPException(401, "Invalid demo password.")
    token = secrets.token_urlsafe(36)
    with _lock:
        for old, exp in list(_sessions.items()):
            if exp <= time.time():
                _sessions.pop(old)
        _sessions[token] = time.time() + 28800
    return {"access_token": token}


def logout(creds: HTTPAuthorizationCredentials = Depends(bearer)):
    if creds:
        with _lock:
            _sessions.pop(creds.credentials, None)
    return {"signed_out": True}


def identity(creds: HTTPAuthorizationCredentials = Depends(bearer)) -> UUID:
    if not creds:
        raise HTTPException(401, "Please sign in.")
    if cfg.judge_access_until and datetime.now(UTC) >= cfg.judge_access_until:
        raise HTTPException(403, "The judging window has closed.")
    token = creds.credentials
    if cfg.app_mode == "local" and _sessions.get(token, 0) > time.time():
        return LOCAL_SUBJECT
    if cfg.app_mode == "supabase" or cfg.local_github_id:
        try:
            r = httpx.get(
                cfg.supabase_url.rstrip("/") + "/auth/v1/user",
                timeout=8,
                headers={
                    "apikey": cfg.supabase_publishable_key,
                    "Authorization": "Bearer " + token,
                },
            )
            if r.is_success:
                data = r.json()
                if not data.get("is_anonymous"):
                    subject = UUID(data["id"])
                    if cfg.app_mode == "supabase":
                        return subject
                    # Only server-maintained GitHub identities can unlock the local demo.
                    for account in data.get("identities") or []:
                        provider_id = account.get("provider_id") or account.get("id")
                        if (
                            account.get("provider") == "github"
                            and str(provider_id) == cfg.local_github_id
                        ):
                            return LOCAL_SUBJECT
                    raise HTTPException(403, "This GitHub account is not linked to the local demo.")
            if r.status_code >= 500:
                raise HTTPException(503, "Sign-in service unavailable.")
        except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError):
            raise HTTPException(503, "Could not validate sign-in.")
    raise HTTPException(401, "Sign in again.")


def workspace(subject: UUID = Depends(identity)):
    with session(subject) as state:
        yield state


# End the transaction before FastAPI sends the response, including admin writes.
work_scope = Depends(workspace, scope="function")


def admin(state=work_scope):
    if state[1].role != "admin":
        raise HTTPException(403, "Workspace admin required.")
    return state
