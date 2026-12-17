from contextlib import contextmanager

import pytest
from fastapi import HTTPException
from starlette.requests import Request
from test_intake import records

from app.core.config import cfg
from app.security import auth
from app.security.limits import client_ip


def submit(api):
    return api.post(
        "/api/v1/feedback",
        json={**records(api), "original_content": "Slow orders", "confirmed": True},
    ).json()


def test_claim_is_conditional(api):
    f = submit(api)
    for complete in [False, True]:
        row = api.post(
            "/api/v1/promises",
            json={"feedback_id": f["id"], "description": f"Call the client {complete}"},
        ).json()
        url = "/api/v1/promises/" + row["id"]
        claim = {"status": "pending", "take_ownership": True}
        assert api.patch(url, json={"status": "completed"} if complete else claim).is_success
        assert api.patch(url, json=claim).status_code == 409
        current = next(p for p in api.get("/api/v1/promises").json() if p["id"] == row["id"])
        assert current["status"] == ("completed" if complete else "pending")
        assert bool(current["owner"]) != complete


def test_interrupted_runs_release_feedback(api, db):
    from app.api.v1.endpoints.runs import BOOT, recover

    f = submit(api)
    conn, a = db
    for state in ["queued", "running"]:
        rid = conn.execute(
            """insert into agent_runs(organization_id,feedback_id,actor_id,memory_mode,experiment,execution_status,started_at)
           values (%s,%s,%s,false,false,%s,%s::timestamptz-interval '1 second') returning id""",
            (a.organization_id, f["id"], a.id, state, BOOT),
        ).fetchone()["id"]

        recover(conn)
        r = conn.execute("select * from agent_runs where id=%s", (rid,)).fetchone()
        assert r["execution_status"] == "failed" and r["completed_at"]


def test_recovered_worker_cannot_resume_writes(api):
    from app.api.v1.endpoints.runs import BOOT, recover
    from app.memory.service import sync
    from app.workflows.graphs import triage
    from app.workflows.nodes.store import persist, retain

    f = submit(api)
    with auth.session(auth.LOCAL_SUBJECT) as (db, a):
        rid = db.execute(
            """insert into agent_runs(organization_id,feedback_id,actor_id,memory_mode,started_at)
               values (%s,%s,%s,true,%s::timestamptz-interval '1 second') returning id""",
            (a.organization_id, f["id"], a.id, BOOT),
        ).fetchone()["id"]
        recover(db)
        db.execute("update feedback set processing_status='in review' where id=%s", (f["id"],))
    stale = {"subject": auth.LOCAL_SUBJECT, "run_id": rid, "feedback": f}
    for func in (persist, retain):
        with pytest.raises(HTTPException, match="no longer active"):
            func(stale)
    with pytest.raises(HTTPException, match="no longer active"):
        sync(auth.LOCAL_SUBJECT, f["client_id"], run_id=rid)
    triage.run(auth.LOCAL_SUBJECT, rid, True, False)
    assert api.get(f"/api/v1/feedback/{f['id']}").json()["processing_status"] == "in review"
    assert (
        api.get(f"/api/v1/agent-runs/{rid}")
        .json()["error_details"]
        .startswith("Analysis interrupted")
    )


@pytest.mark.parametrize("url", ["/api/v1/feedback", "/api/v1/settings"])
def test_failed_commit_cannot_return_success(api, monkeypatch, url):
    @contextmanager
    def fail(subject):
        with original(subject) as state:
            yield state
            raise HTTPException(409, "Commit failed")

    original = auth.session
    monkeypatch.setattr(auth, "session", fail)
    assert api.get(url).status_code == 409


def test_streaming_body_limit(api):
    data = iter([b" " * 50001, b" " * 50000])
    assert (
        api.post(
            "/api/v1/feedback", content=data, headers={"content-type": "application/json"}
        ).status_code
        == 413
    )


def test_proxy_identity_is_opt_in(monkeypatch):
    scope = {
        "type": "http",
        "headers": [(b"x-forwarded-for", b"192.0.2.5, 192.0.2.6")],
        "client": ("127.0.0.1", 80),
    }
    assert client_ip(Request(scope)) == "127.0.0.1"
    monkeypatch.setattr(cfg, "trusted_proxy_hops", 1)
    assert client_ip(Request(scope)) == "192.0.2.6"
    assert client_ip(Request({**scope, "headers": []})) == "127.0.0.1"
