from datetime import UTC, datetime
from time import perf_counter

import httpx
import psycopg
from fastapi import HTTPException
from fastapi.encoders import jsonable_encoder
from langgraph.graph import END, START, StateGraph
from psycopg.types.json import Jsonb

from app.agents.extraction.service import extract
from app.repositories.db import audit, one, session
from app.services.providers import credential
from app.workflows.nodes.decision import assess_cases, retrieve
from app.workflows.nodes.store import persist, retain
from app.workflows.state.model import RunState


def validate(state: RunState):
    with session(state["subject"]) as (db, _):
        f = one(
            db,
            """select f.*,c.name client,p.name project,p.repository_url,m.enabled from feedback f join projects p on p.id=f.project_id
        join clients c on c.id=f.client_id join memory_settings m on m.client_id=c.id
        join agent_runs r on r.feedback_id=f.id where r.id=%s and r.execution_status in ('queued','running')""",
            state["run_id"],
        )
        if state["memory"] and not f["enabled"]:
            raise HTTPException(409, "Memory disabled")
        result = {"feedback": f, "provider": "off"}
        if state["memory"]:
            result["provider"] = credential(db, "memory").memory_mode
        return result


def extraction(state: RunState):
    before = perf_counter()
    # Never store the key (even encrypted) in graph state, events or results.
    with session(state["subject"]) as (db, _):
        ai = credential(db, "ai")
    text = state["feedback"]["original_content"]
    issues, tokens = extract(text, account=ai) if ai.managed else extract(text)
    return {
        "model": ai.model,
        "ai_provider": ai.provider,
        "issues": issues,
        "model_tokens": tokens,
        "model_ms": round(1000 * (perf_counter() - before)),
    }


def build():
    g = StateGraph(RunState)
    for name, fn in [
        ("validate", validate),
        ("extract", extraction),
        ("recall", retrieve),
        ("assess", assess_cases),
        ("draft", persist),
        ("retain", retain),
    ]:
        g.add_node(name, fn)
    g.add_edge(START, "validate")
    g.add_edge("validate", "extract")
    g.add_conditional_edges("extract", lambda s: "recall" if s["memory"] else "assess")
    g.add_edge("recall", "assess")
    g.add_conditional_edges("assess", lambda s: "retain" if s["experiment"] else "draft")
    g.add_conditional_edges("draft", lambda s: "retain" if s["memory"] else END)
    g.add_edge("retain", END)
    return g.compile()


graph = build()


def run(subject, run_id, mode, experiment):
    state = RunState(
        subject=subject,
        run_id=run_id,
        memory=mode,
        experiment=experiment,
        documents=[],
        events=[],
        ticket_ids=[],
    )
    start = previous = perf_counter()
    status = "complete"
    error = None
    result = {}
    try:
        for chunk in graph.stream(state, stream_mode="updates"):
            for node, updates in chunk.items():
                state.update(updates or {})
                now = perf_counter()
                state["events"].append(
                    {
                        "stage": node,
                        "ms": round((now - previous) * 1000),
                        "time": datetime.now(UTC).isoformat(),
                    }
                )
                previous = now
                with session(subject) as (db, _):
                    updated = db.execute(
                        """update agent_runs set execution_status='running',events=%s where id=%s
                        and execution_status in ('queued','running')""",
                        (Jsonb(state["events"]), run_id),
                    )
                    if not updated.rowcount:
                        return
        result = {
            "reported_at": state["feedback"]["submitted_at"],
            "timeline_checked": True,
            "decisions": state["decisions"],
            "evidence": state["documents"],
            "off": state["paired"],
            "ticket_ids": state["ticket_ids"],
            "retention": state.get("retention"),
            "model": state["model"],
            "ai_provider": state["ai_provider"],
            "tokens": state["model_tokens"],
            "provider": state["provider"],
            "latency_ms": round(1000 * (perf_counter() - start)),
            "decision_ms": sum(
                e["ms"] for e in state["events"] if e["stage"] in ["extract", "recall", "assess"]
            ),
        }
        if state.get("retention", {}).get("failed"):
            status = "retention_pending"
    except Exception as exc:  # noqa: BLE001 - job boundary, store only a sanitized failure
        status = "failed"
        error = type(exc).__name__
        if isinstance(exc, httpx.HTTPStatusError):
            error = f"{exc.request.url.host} returned HTTP {exc.response.status_code}"
        if isinstance(exc, HTTPException):
            error = exc.detail
        if isinstance(exc, psycopg.Error):
            error = "Database operation failed"
        if isinstance(exc, RuntimeError) and "Groq" in str(exc):
            error = "Configure Groq on the server."
    with session(subject) as (db, a):
        row = db.execute(
            """update agent_runs set execution_status=%s,result=%s,error_details=%s,completed_at=now()
             where id=%s and execution_status in ('queued','running') returning feedback_id""",
            (status, Jsonb(jsonable_encoder(result)), error, run_id),
        ).fetchone()
        if not row:
            return
        if not experiment:
            db.execute(
                "update feedback set processing_status=%s where id=%s and processing_status<>'resolved'",
                ("failed" if error else "in review", row["feedback_id"]),
            )
        audit(db, a, status, "run", run_id)
