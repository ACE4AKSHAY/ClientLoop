"""One-time operator command to sync the fictional Cedar fixture before hosting."""

import asyncio
import sys
from pathlib import Path
from uuid import UUID

from fastapi import BackgroundTasks

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.api.v1.endpoints.runs import Options, process
from app.core.config import cfg
from app.memory.service import sync
from app.repositories.db import one, pool, session


def prepare(subject: UUID):
    with session(subject) as (db, actor):
        fixture = one(db, "select settings->>'fixture' as name from organizations")
        if (
            fixture["name"] != "cedar-judge-v1"
            or actor.email != "fixture@example.test"
            or actor.role != "admin"
        ):
            raise SystemExit(
                "Supply the fictional author from the dedicated Cedar fixture."
            )
        reports = db.execute(
            "select id, client_id, source from feedback order by submitted_at desc"
        ).fetchall()
        if len(reports) != 6 or any(f["source"] != "synthetic" for f in reports):
            raise SystemExit("Expected only the six synthetic reports.")
        latest = reports[0]
        existing = db.execute(
            """select id from agent_runs where feedback_id=%s and experiment
               and execution_status='complete' and jsonb_array_length(result->'evidence')>0
               order by started_at desc limit 1""",
            (latest["id"],),
        ).fetchone()
    if existing:
        print("Cedar already has a saved comparison. No provider calls made.")
        return
    status = sync(subject, latest["client_id"], manual=True)
    print(
        f"Retained {status['saved']} documents. Failed {status['failed']}.", flush=True
    )
    if status["failed"]:
        raise SystemExit("Check the Hindsight configuration before retrying.")
    tasks = BackgroundTasks()
    job = process(latest["id"], Options(compare=True), tasks, subject)
    asyncio.run(tasks())
    with session(subject) as (db, _):
        run = one(
            db, "select execution_status, result from agent_runs where id=%s", job["id"]
        )
        result = run["result"]
        if run["execution_status"] != "complete" or not result.get("evidence"):
            raise SystemExit(
                "Check the run and allow time for Hindsight indexing before retrying."
            )
        print(f"Compared {len(result['evidence'])} sources using {result['provider']}.")
        print("Open /compare/" + str(latest["id"]))


if __name__ == "__main__":
    if (
        cfg.app_mode != "supabase"
        or cfg.judge_organization_id
        or cfg.memory_provider != "hindsight"
    ):
        raise SystemExit(
            "Use the hosted operator environment before enabling judge access."
        )
    if not cfg.hindsight_api_key or not cfg.groq_api_key:
        raise SystemExit("Configure Hindsight and Groq on the operator machine.")
    author = UUID(input("Fictional author reference from the seed query: ").strip())
    with pool:
        prepare(author)
