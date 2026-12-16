from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field

from app.core.config import cfg
from app.memory import service
from app.repositories.db import audit, one
from app.schemas.intake import Form
from app.security.auth import admin, workspace

router = APIRouter(prefix="/clients/{cid}/memory")


class Query(Form):
    project_id: UUID
    query: str = Field(min_length=2, max_length=800)
    reflect: bool = False


class Policy(Form):
    enabled: bool
    retention_days: int = Field(default=365, ge=1, le=3650)


@router.get("")
def list_docs(cid: UUID, state=Depends(workspace)):
    db, _ = state
    info = service.settings(db, cid)
    rows = db.execute(
        "select *,created_at+make_interval(days=>%s)<=now() expired from memories where client_id=%s order by occurred_at desc",
        (info["retention_days"], cid),
    ).fetchall()
    return {"provider": cfg.memory_provider, "policy": info, "documents": rows}


@router.patch("/settings")
def update(cid: UUID, data: Policy, state=Depends(admin)):
    db, a = state
    r = one(
        db,
        "update memory_settings set enabled=%s,retention_days=%s where client_id=%s returning *",
        data.enabled,
        data.retention_days,
        cid,
    )
    audit(db, a, "policy changed", "client", cid)
    return r


@router.post("/recall")
def recall(cid: UUID, data: Query, state=Depends(workspace)):
    db, a = state
    try:
        docs, reflection = service.recall(
            db, cid, data.project_id, data.query, reflect=data.reflect
        )
    except httpx.HTTPError:
        raise HTTPException(502, "Hindsight retrieval failed.")
    audit(db, a, "reflected" if data.reflect else "recalled", "client", cid)
    return {"documents": docs, "reflection": reflection, "provider": cfg.memory_provider}


@router.post("/sync")
def sync(cid: UUID, state=Depends(admin)):
    db, a = state
    result = service.sync(db, cid)
    audit(db, a, "synced", "client", cid)
    return result


@router.delete("/{mid}")
def remove(cid: UUID, mid: UUID, state=Depends(admin)):
    db, a = state
    try:
        service.forget(db, cid, mid)
    except httpx.HTTPError:
        raise HTTPException(502, "Remote deletion unconfirmed. Try again.")
    audit(db, a, "deleted", "memory", mid)
    return {"deleted": mid}
