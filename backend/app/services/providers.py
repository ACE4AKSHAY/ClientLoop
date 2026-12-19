"""Resolve provider credentials inside the caller's RLS-scoped transaction."""

from dataclasses import dataclass, field
from typing import Literal
from uuid import UUID

from cryptography.fernet import Fernet, InvalidToken
from fastapi import HTTPException

from app.core.config import cfg
from app.repositories.db import one

Slot = Literal["ai", "memory"]
AI_MODELS = {
    "groq": "openai/gpt-oss-120b",
    "openai": "gpt-4o-mini",
    "openrouter": "openai/gpt-4o-mini",
}
HINDSIGHT_CLOUD = "https://api.hindsight.ai"


def vault():
    try:
        return Fernet(cfg.workspace_encryption_key.get_secret_value())
    except (ValueError, TypeError):
        raise HTTPException(503, "The server needs a workspace encryption key.") from None


def storage_ready():
    try:
        vault()
        return True
    except HTTPException:
        return False


def binding(org, slot, provider):
    return f"{org}:{slot}:{provider}:".encode()


@dataclass(frozen=True)
class Credential:
    org: UUID
    slot: Slot
    provider: str
    managed: bool
    ciphertext: bytes | None = field(repr=False)

    @property
    def model(self):
        return AI_MODELS[self.provider] if self.managed else cfg.groq_model

    @property
    def memory_mode(self):
        return "hindsight" if self.ciphertext else cfg.memory_provider

    @property
    def configured(self):
        if self.managed:
            return bool(self.ciphertext)
        return bool(cfg.groq_api_key if self.slot == "ai" else cfg.hindsight_api_key)

    @property
    def source(self):
        if not self.configured:
            return "missing"
        return "workspace" if self.managed else "server"

    def reveal(self):
        if not self.managed:
            return cfg.groq_api_key if self.slot == "ai" else cfg.hindsight_api_key
        if not self.ciphertext:
            label = "AI" if self.slot == "ai" else "Hindsight"
            raise HTTPException(409, f"Add a workspace {label} key in Integrations.")
        prefix = binding(self.org, self.slot, self.provider)
        try:
            value = vault().decrypt(self.ciphertext)
            if not value.startswith(prefix):
                raise InvalidToken
            return value[len(prefix) :].decode()
        except InvalidToken:
            raise HTTPException(
                503, "Cannot unlock the workspace key. Check server configuration."
            ) from None


def credential(db, slot: Slot):
    row = one(
        db,
        """select o.id,o.personal_owner,p.provider,p.ciphertext
           from organizations o left join provider_credentials p
             on p.organization_id=o.id and p.slot=%s""",
        slot,
    )
    # Personal workspaces never consume operator credits. Pre-existing teams
    # keep their server defaults until the admin takes over a slot.
    return Credential(
        row["id"],
        slot,
        row["provider"] or ("groq" if slot == "ai" else "hindsight"),
        row["personal_owner"] is not None or row["provider"] is not None,
        row["ciphertext"],
    )


def save(db, actor, slot: Slot, provider, secret):
    encrypted = vault().encrypt(binding(actor.organization_id, slot, provider) + secret.encode())
    db.execute(
        """insert into provider_credentials (organization_id,slot,provider,ciphertext)
           values (%s,%s,%s,%s)
           on conflict (organization_id,slot) do update
           set provider=excluded.provider,ciphertext=excluded.ciphertext""",
        (actor.organization_id, slot, provider, encrypted),
    )
