from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException

from app.core.config import cfg
from app.repositories.db import one, session
from app.schemas.intake import Form
from app.security.auth import identity, work_scope
from app.security.judging import reserve_action
from app.services.providers import credential
from app.workflows.graphs.triage import run

router = APIRouter()
BOOT = datetime.now(UTC)


def recover(db):
    # This deployment runs one API process. RLS limits cleanup to the caller's workspace.
    db.execute(
        """update agent_runs set execution_status='failed',
        error_details='Analysis interrupted. Start a new run.',completed_at=now()
        where execution_status in ('queued','running')
        and (started_at < %s or started_at < now()-interval '30 minutes')""",
        (BOOT,),
    )


class Options(Form):
    memory: bool = True
    compare: bool = False


@router.post("/feedback/{fid}/process", status_code=202)
def process(fid: UUID, data: Options, tasks: BackgroundTasks, subject: UUID = Depends(identity)):
    with session(subject) as (db, a):
        policy = one(
            db,
            "select m.enabled, f.source from memory_settings m join feedback f on f.client_id=m.client_id where f.id=%s",
            fid,
        )
        if data.compare and (not data.memory or not policy["enabled"]):
            raise HTTPException(409, "Enable client memory to compare runs.")
        if cfg.judge_organization_id:
            if not data.compare or policy["source"] != "synthetic":
                raise HTTPException(403, "Use Compare memory on a synthetic report.")
            reserve_action(db, a)
        mode = data.memory and policy["enabled"]
        ai = credential(db, "ai")
        if ai.managed:
            ai.reveal()
        if mode:
            memory = credential(db, "memory")
            if memory.managed and memory.memory_mode == "hindsight":
                memory.reveal()
        recover(db)
        row = one(
            db,
            """insert into agent_runs(organization_id,feedback_id,actor_id,memory_mode,experiment)
             values (%s,%s,%s,%s,%s) returning id,execution_status""",
            a.organization_id,
            fid,
            a.id,
            mode,
            data.compare,
        )
    tasks.add_task(run, subject, row["id"], mode, data.compare)
    return row


@router.get("/agent-runs")
def runs(state=work_scope):
    recover(state[0])
    return (
        state[0]
        .execute("""select r.id,r.started_at,r.completed_at,r.execution_status,r.error_details,r.feedback_id,
        r.memory_mode,r.experiment,c.name client,r.result->'decisions'->0->'recurrence'->>'kind' recurrence
        from agent_runs r join feedback f on f.id=r.feedback_id join clients c on c.id=f.client_id order by started_at desc limit 150""")
        .fetchall()
    )


@router.get("/agent-runs/{rid}")
def status(rid: UUID, state=work_scope):
    recover(state[0])
    return one(state[0], "select * from agent_runs where id=%s", rid)


@router.get("/agent-runs/{rid}/events")
def events(rid: UUID, state=work_scope):
    return status(rid, state)["events"]
