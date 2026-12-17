from datetime import date
from hashlib import sha256

from psycopg.types.json import Jsonb

from app.agents.recurrence.score import fingerprint
from app.memory.service import stage, stage_promise, sync
from app.repositories.db import audit, lock_active_run, one, session
from app.workflows.state.model import RunState


def promise_date(when, quote):
    if not when or when not in quote:
        return None
    try:
        return date.fromisoformat(when)
    except ValueError:
        return None


def persist(state: RunState):
    f = state["feedback"]
    ids = []
    with session(state["subject"]) as (db, a):
        lock_active_run(db, state["run_id"])
        for index, d in enumerate(state["decisions"]):
            issue = d["issue"]
            # One stable draft per source and extracted position. Reprocessing cannot republish.
            key = sha256(f"{f['id']}:{index}".encode()).hexdigest()
            linked = d["recurrence"]["link_to"]
            if linked:
                ids.append(linked)
                continue
            existing = db.execute("select id from tickets where dedup_key=%s", (key,)).fetchone()
            if existing:
                ids.append(str(existing["id"]))
                continue
            ext = one(
                db,
                """insert into extracted_issues(organization_id,feedback_id,run_id,category,feature,summary,severity,urgency,confidence,structured_data)
               values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) returning id""",
                a.organization_id,
                f["id"],
                state["run_id"],
                issue["category"],
                issue["feature"],
                issue["summary"],
                issue["severity"],
                issue["urgency"],
                issue["confidence"],
                Jsonb(issue),
            )
            t = one(
                db,
                """insert into tickets(organization_id,feedback_id,issue_id,title,body,priority,repository,dedup_key,status)
               values (%s,%s,%s,%s,%s,%s,%s,%s,%s) returning id""",
                a.organization_id,
                f["id"],
                ext["id"],
                d["ticket"]["title"],
                d["ticket"]["body"],
                d["priority"]["level"],
                f["repository_url"],
                key,
                "review" if issue["review"] else "draft",
            )
            ids.append(str(t["id"]))
            if d["developers"]:
                dev = d["developers"][0]
                db.execute(
                    """insert into assignments(organization_id,ticket_id,developer_id,assignment_reason,recommendation_confidence)
                    values (%s,%s,%s,%s,%s)""",
                    (a.organization_id, t["id"], dev["id"], dev["reason"], dev["confidence"]),
                )
            for p in issue["commitments"]:
                if not p["certain"]:
                    continue
                deadline = promise_date(p["deadline"], p["quote"])
                db.execute(
                    """insert into client_promises(organization_id,client_id,project_id,description,deadline,source_feedback_id,ticket_id)
                 values (%s,%s,%s,%s,%s,%s,%s) on conflict do nothing""",
                    (
                        a.organization_id,
                        f["client_id"],
                        f["project_id"],
                        p["quote"],
                        deadline,
                        f["id"],
                        t["id"],
                    ),
                )
            audit(db, a, "drafted", "ticket", t["id"])
    return {"ticket_ids": ids}


def retain(state: RunState):
    f = state["feedback"]
    with session(state["subject"]) as (db, _):
        lock_active_run(db, state["run_id"])
        if not any(i["review"] for i in state["issues"]) and not all(
            d["recurrence"]["link_to"] for d in state["decisions"]
        ):
            meta = {
                "feature": " ".join(i["feature"] for i in state["issues"]),
                "fingerprint": fingerprint(f["original_content"]),
            }
            stage(db, f, "feedback", f["id"], "Reported by client: " + f["original_content"], meta)
            for category, field in (
                ("preference", "preferences"),
                ("requirement", "requirements"),
                ("decision", "decisions"),
            ):
                # An exact source quote is required. A reviewed note always wins.
                quotes = list(
                    dict.fromkeys(
                        q.strip()
                        for i in state["issues"]
                        for q in i.get(field, [])
                        if len(q.strip()) >= 4 and q.strip() in f["original_content"]
                    )
                )
                if quotes:
                    stage(
                        db,
                        f,
                        category,
                        f["id"],
                        " • ".join(quotes),
                        {"verbatim": True},
                        insert_only=True,
                    )
            for p in db.execute(
                "select * from client_promises where source_feedback_id=%s and status='pending'",
                (f["id"],),
            ).fetchall():
                stage_promise(db, f, p, meta)
    return {"retention": sync(state["subject"], f["client_id"], run_id=state["run_id"])}
