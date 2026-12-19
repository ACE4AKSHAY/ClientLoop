from typing import Literal
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field

from app.agents.extraction.service import minimize
from app.core.config import cfg
from app.memory import service
from app.repositories.db import audit, one, session
from app.schemas.intake import Form
from app.security.auth import admin, identity, work_scope
from app.security.judging import reserve_action
from app.services.providers import credential

router = APIRouter(prefix="/clients/{cid}/memory")


class Query(Form):
    project_id: UUID
    query: str = Field(min_length=2, max_length=800)
    reflect: bool = False
    shared: bool = False


class Note(Form):
    feedback_id: UUID
    category: Literal["preference", "requirement", "decision", "shared"]
    content: str = Field(min_length=4, max_length=600)
    resolution_id: UUID | None = None
    reviewed: bool


@router.post("/notes", status_code=201)
def add_note(cid: UUID, data: Note, state=Depends(admin)):
    db, a = state
    f = one(
        db,
        """select f.*,c.name client,p.name project from feedback f
          join clients c on c.id=f.client_id join projects p on p.id=f.project_id
          where f.id=%s and f.client_id=%s""",
        data.feedback_id,
        cid,
    )
    if not data.reviewed:
        raise HTTPException(409, "Review the source before saving.")
    source = f["id"]
    if data.category == "shared":
        source = one(
            db,
            """select r.id from resolutions r join tickets t on t.id=r.ticket_id
                where r.id=%s and r.verified and t.feedback_id=%s""",
            data.resolution_id,
            f["id"],
        )["id"]
        if (
            minimize(data.content) != data.content
            or any(f[k].casefold() in data.content.casefold() for k in ("client", "project"))
            or "://" in data.content
            or "@" in data.content
            or f["original_content"] in data.content
        ):
            raise HTTPException(
                422, "Write a general lesson without client details, links or identifiers."
            )
    elif data.content not in f["original_content"]:
        raise HTTPException(422, "Select the exact text from the original feedback.")
    item = service.stage(
        db,
        f,
        data.category,
        source,
        data.content,
        {"reviewed": True},
        one(db, "select clock_timestamp() as ts")["ts"],
    )
    if not item:
        raise HTTPException(409, "Client memory is disabled or the note is empty.")
    audit(db, a, "approved " + data.category, "memory", item["id"])
    return {"id": item["id"], "status": item["status"]}


class Policy(Form):
    enabled: bool
    retention_days: int = Field(default=365, ge=1, le=3650)


@router.get("")
def list_docs(cid: UUID, state=work_scope):
    db, _ = state
    info = service.settings(db, cid)
    rows = db.execute(
        "select *,created_at+make_interval(days=>%s)<=now() expired from memories where client_id=%s order by occurred_at desc",
        (info["retention_days"], cid),
    ).fetchall()
    return {"provider": credential(db, "memory").memory_mode, "policy": info, "documents": rows}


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
def recall(cid: UUID, data: Query, subject: UUID = Depends(identity)):
    if cfg.judge_organization_id:
        if data.reflect or data.shared:
            raise HTTPException(403, "For judging, leave reflection and shared search off.")
        # Commit before remote I/O so failures count and a slow query holds no quota lock.
        with session(subject) as (db, actor):
            one(db, "select id from projects where client_id=%s and id=%s", cid, data.project_id)
            reserve_action(db, actor)
    with session(subject) as state:
        return retrieve(cid, data, state)


def retrieve(cid, data, state):
    db, a = state
    try:
        if data.shared:
            if not service.settings(db, cid)["enabled"]:
                raise HTTPException(409, "Memory disabled for this client.")
            one(db, "select id from projects where client_id=%s and id=%s", cid, data.project_id)
            if data.reflect:
                raise HTTPException(409, "Use source links for shared engineering notes.")
            docs, reflection = service.shared(db, data.query)
        else:
            docs, reflection = service.recall(
                db, cid, data.project_id, data.query, reflect=data.reflect
            )
    except (httpx.HTTPError, RuntimeError, ValueError, KeyError):
        raise HTTPException(502, "Hindsight retrieval failed.")
    audit(
        db,
        a,
        "searched team notes" if data.shared else "reflected" if data.reflect else "recalled",
        "client",
        cid,
    )
    return {
        "documents": docs,
        "reflection": reflection,
        "provider": credential(db, "memory").memory_mode,
    }


@router.post("/sync")
def sync(cid: UUID, subject: UUID = Depends(identity)):
    return service.sync(subject, cid, manual=True)


@router.delete("/{mid}")
def remove(cid: UUID, mid: UUID, state=Depends(admin)):
    db, a = state
    try:
        service.forget(db, cid, mid)
    except (httpx.HTTPError, RuntimeError, ValueError):
        raise HTTPException(502, "Remote deletion unconfirmed. Try again.")
    audit(db, a, "deleted", "memory", mid)
    return {"deleted": mid}
