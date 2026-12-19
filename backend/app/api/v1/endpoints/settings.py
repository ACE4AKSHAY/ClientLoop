from fastapi import APIRouter, Depends, HTTPException
from pydantic import SecretStr

from app.core.config import cfg
from app.repositories.db import audit, one
from app.schemas.intake import Form, Name
from app.security.auth import LOCAL_SUBJECT, admin, work_scope
from app.services.providers import AI_MODELS, Slot, credential, save, storage_ready

router = APIRouter()


class Organization(Form):
    name: Name


@router.get("/settings")
def settings(state=work_scope):
    db, a = state
    org = one(db, "select name,id from organizations")
    ai = credential(db, "ai")
    memory = credential(db, "memory")
    return {
        **org,
        "role": a.role,
        "auth": cfg.app_mode,
        "memory": memory.memory_mode,
        "model": ai.model,
        "hindsight_configured": memory.configured,
        "groq_configured": ai.provider == "groq" and ai.configured,
        "providers": {
            "editable": a.role == "admin" and a.auth_user_id != LOCAL_SUBJECT,
            "storage_ready": storage_ready(),
            "ai": ai.provider,
            "ai_source": ai.source,
            "memory_source": memory.source,
            "models": AI_MODELS,
        },
        "supabase_configured": bool(cfg.supabase_url and cfg.supabase_publishable_key),
    }


class ProviderKey(Form):
    provider: str
    key: SecretStr


def key_admin(state=Depends(admin)):
    if state[1].auth_user_id == LOCAL_SUBJECT:
        raise HTTPException(403, "The password demo uses server settings.")
    return state


@router.put("/integrations/keys/{slot}")
def set_key(slot: Slot, data: ProviderKey, state=Depends(key_admin)):
    db, actor = state
    if data.provider not in (AI_MODELS if slot == "ai" else {"hindsight"}):
        raise HTTPException(422, "Choose an available provider.")
    secret = data.key.get_secret_value().strip()
    if not (
        12 <= len(secret) <= 1024
        and secret.isascii()
        and secret.isprintable()
        and " " not in secret
    ):
        raise HTTPException(422, "Enter a valid API key without spaces.")
    # Check the more specific OpenRouter prefix before the common sk- prefix.
    prefixes = (
        ("gsk_", "groq"),
        ("hsk_", "hindsight"),
        ("sk-or-", "openrouter"),
        ("sk-", "openai"),
    )
    issuer = next((name for prefix, name in prefixes if secret.startswith(prefix)), None)
    if issuer and data.provider != issuer:
        raise HTTPException(422, "The key does not match the selected provider.")
    save(db, actor, slot, data.provider, secret)
    audit(db, actor, f"{slot} key saved", "organization", actor.organization_id)
    return {"saved": True}


@router.delete("/integrations/keys/{slot}")
def clear_key(slot: Slot, state=Depends(key_admin)):
    db, actor = state
    one(
        db,
        """update provider_credentials set ciphertext=null
        where slot=%s and ciphertext is not null returning slot""",
        slot,
    )
    audit(db, actor, f"{slot} key removed", "organization", actor.organization_id)
    return {"removed": True}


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
