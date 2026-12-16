from fastapi import APIRouter, Depends

from app.core.config import cfg
from app.repositories.db import audit, one
from app.schemas.intake import Form, Name
from app.security.auth import admin, workspace

router = APIRouter()


class Organization(Form):
    name: Name


@router.get("/settings")
def settings(state=Depends(workspace)):
    db, a = state
    org = one(db, "select name,id from organizations")
    return {
        **org,
        "role": a.role,
        "auth": cfg.app_mode,
        "memory": cfg.memory_provider,
        "model": cfg.groq_model,
        "hindsight_configured": bool(cfg.hindsight_api_key),
        "groq_configured": bool(cfg.groq_api_key),
        "supabase_configured": bool(cfg.supabase_url and cfg.supabase_publishable_key),
    }


@router.patch("/settings")
def update(data: Organization, state=Depends(admin)):
    db, a = state
    one(db, "update organizations set name=%s returning id", data.name)
    audit(db, a, "renamed", "organization", a.organization_id)
    return settings(state)


@router.get("/audit-logs")
def logs(state=Depends(admin)):
    return (
        state[0].execute("select * from audit_logs order by created_at desc limit 300").fetchall()
    )
