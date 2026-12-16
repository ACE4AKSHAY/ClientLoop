import re
from uuid import UUID

import httpx
from fastapi import HTTPException
from psycopg.types.json import Jsonb

from app.agents.extraction.service import minimize
from app.core.config import cfg
from app.memory.hindsight.client import Hindsight
from app.repositories.db import one


def settings(db, cid):
    return one(
        db,
        "select c.memory_bank_id,m.* from memory_settings m join clients c on c.id=m.client_id where c.id=%s",
        cid,
    )


def stage(db, f, kind, source, content, meta, when=None):
    if not settings(db, f["client_id"])["enabled"]:
        return None
    clean = minimize(content)[:1800]
    if not clean.strip():
        return None
    return one(
        db,
        """insert into memories(organization_id,client_id,project_id,feedback_id,source_id,category,content,metadata,occurred_at)
       values (%s,%s,%s,%s,%s,%s,%s,%s,%s)
       on conflict(organization_id,category,source_id) do update set content=excluded.content,metadata=excluded.metadata,
       status=case when memories.content=excluded.content then memories.status else 'pending' end returning *""",
        f["organization_id"],
        f["client_id"],
        f["project_id"],
        f["id"],
        source,
        kind,
        clean,
        Jsonb(meta),
        when or f["submitted_at"],
    )


def sync(db, cid):
    config = settings(db, cid)
    if not config["enabled"]:
        raise HTTPException(409, "Memory disabled for this client.")
    status = "retained" if cfg.memory_provider == "hindsight" else "local"
    docs = db.execute(
        """select * from memories where client_id=%s and status<>%s
        and created_at > now()-make_interval(days=>%s) order by occurred_at limit 10 for update skip locked""",
        (cid, status, config["retention_days"]),
    ).fetchall()
    failed = 0
    for m in docs:
        try:
            if status == "retained":
                Hindsight(config["memory_bank_id"]).retain(m)
            db.execute(
                "update memories set status=%s,last_error=null where id=%s", (status, m["id"])
            )
        except (httpx.HTTPError, ValueError, RuntimeError) as e:
            db.execute(
                "update memories set status='failed',last_error=%s where id=%s",
                (type(e).__name__, m["id"]),
            )
            failed += 1
    return {"provider": cfg.memory_provider, "saved": len(docs) - failed, "failed": failed}


def recall(db, cid, project, query, exclude=None, reflect=False):
    config = settings(db, cid)
    if not config["enabled"]:
        raise HTTPException(409, "Memory disabled for this client.")
    one(db, "select id from projects where client_id=%s and id=%s", cid, project)
    base = """select m.* from memories m where m.client_id=%s and m.project_id=%s
          and m.feedback_id is distinct from %s and m.created_at>now()-make_interval(days=>%s)
          and (m.category<>'promise' or exists(select 1 from client_promises p where p.id=m.source_id and p.status='pending'))
          and (m.category<>'resolution' or exists(select 1 from resolutions r where r.id=m.source_id and r.verified))"""
    args = (cid, project, exclude, config["retention_days"])
    query = minimize(query)
    if cfg.memory_provider == "local":
        if reflect:
            raise HTTPException(409, "Reflection requires Hindsight.")
        rows = db.execute(
            base + " and status='local' order by occurred_at desc limit 60", args
        ).fetchall()
        terms = set(re.findall(r"\w{4,}", query.lower()))
        docs = [m for m in rows if terms.intersection(re.findall(r"\w{4,}", m["content"].lower()))]
        return docs[:8], None
    if not db.execute(base + " and m.status='retained' limit 1", args).fetchone():
        return [], None
    provider = Hindsight(config["memory_bank_id"])
    facts, answer = provider.query(project, query, reflect)
    refs = []
    for fact in facts:
        try:
            ref = UUID(str(fact.get("document_id")))
        except ValueError:
            continue
        if ref not in refs:
            refs.append(ref)
    if not refs:
        return [], None
    rows = db.execute(base + " and m.status='retained' and m.id=any(%s)", (*args, refs)).fetchall()
    rows.sort(key=lambda r: refs.index(r["id"]))
    return rows[:8], answer if len(rows) == len(refs) and len(rows) <= 8 else None


def forget(db, cid, mid):
    c = settings(db, cid)
    row = one(db, "select * from memories where client_id=%s and id=%s for update", cid, mid)
    if row["status"] != "local" or cfg.memory_provider == "hindsight":
        Hindsight(c["memory_bank_id"]).remove(mid)
    db.execute("delete from memories where id=%s", (mid,))
