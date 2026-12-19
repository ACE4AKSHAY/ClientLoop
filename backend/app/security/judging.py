"""Reserve one live judge action before contacting a provider."""

from fastapi import HTTPException

from app.core.config import cfg
from app.repositories.db import audit, one


def reserve_action(db, actor):
    # Serialize reservations across concurrent requests. The audit survives API restarts.
    org = actor.organization_id
    one(db, "select id from organizations where id=%s for update", org)
    count = one(
        db,
        "select count(*) n from audit_logs where organization_id=%s and action='judge action'",
        org,
    )["n"]
    if count >= cfg.judge_action_limit:
        raise HTTPException(429, "Live demo limit reached. You can still view saved comparisons.")
    audit(db, actor, "judge action", "organization", org)
