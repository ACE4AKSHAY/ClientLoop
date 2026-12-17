from fastapi import HTTPException
from test_graph import issue
from test_intake import records

from app.core.config import cfg
from app.integrations.github.client import GitHub
from app.workflows.graphs import triage


def test_approval_and_reconcile(api, monkeypatch):
    monkeypatch.setattr(
        cfg, "github_organization_id", api.get("/api/v1/me").json()["organization_id"]
    )
    monkeypatch.setattr(cfg, "github_repository", "team/sandbox")
    monkeypatch.setattr(cfg, "github_token", "test-only")
    monkeypatch.setattr(
        GitHub, "inspect", lambda self: {"repository": self.repo, "collaborators": []}
    )
    monkeypatch.setattr(triage, "extract", lambda _: ([{**issue, "review": True}], 12))
    assert api.post(
        "/api/v1/integrations/github/connect", json={"repository": "team/sandbox"}
    ).is_success
    calls = []

    def failed(self, ticket, owner):
        calls.append(1)
        raise HTTPException(502, "Unconfirmed.")

    monkeypatch.setattr(GitHub, "create", failed)
    f = api.post(
        "/api/v1/feedback", json={**records(api), "original_content": "slow", "confirmed": True}
    ).json()
    run = api.post("/api/v1/feedback/" + f["id"] + "/process", json={}).json()
    tid = api.get("/api/v1/agent-runs/" + run["id"]).json()["result"]["ticket_ids"][0]
    url = "/api/v1/tickets/" + tid
    assert api.post(url + "/approve", json={"approved": False}).status_code == 409
    assert api.post(url + "/approve", json={"approved": True}).status_code == 409
    payload = {"approved": True, "reviewed": True, "preview": api.get(url).json()["preview"]}
    assert api.patch(
        url, json={"title": "Updated title", "body": "Revised after preview"}
    ).is_success
    assert api.post(url + "/approve", json=payload).status_code == 409
    payload["preview"] = api.get(url).json()["preview"]
    assert api.post(url + "/approve", json={**payload, "assignee": "unknown"}).status_code == 409
    assert not calls
    assert api.post(url + "/approve", json=payload).status_code == 502
    assert api.get(url).json()["status"] == "uncertain"
    assert api.post(url + "/approve", json=payload).status_code == 409
    monkeypatch.setattr(
        GitHub,
        "find",
        lambda self, tid: {
            "id": int(tid.int % 10**16),
            "number": int(tid.int % 10**7),
            "html_url": "https://github.com/team/sandbox/issues/1",
            "state": "open",
        },
    )
    assert api.post(url + "/sync").json()["github_issue_number"] > 0
    assert api.post(url + "/approve", json=payload).json()["github_issue_number"] > 0
    assert len(calls) == 1


def test_verify_before_reuse(api, monkeypatch):
    monkeypatch.setattr(triage, "extract", lambda _: ([issue], 55))
    ids = records(api)
    dev = api.post(
        "/api/v1/developers",
        json={"name": "Rahul", "skills": ["dashboard"], "project_ids": [ids["project_id"]]},
    ).json()

    def submit(content):
        f = api.post(
            "/api/v1/feedback", json={**ids, "original_content": content, "confirmed": True}
        ).json()
        run = api.post("/api/v1/feedback/" + f["id"] + "/process", json={}).json()
        return api.get("/api/v1/agent-runs/" + run["id"]).json()["result"]

    tid = submit("Dashboard loads slowly")["ticket_ids"][0]
    from app.repositories.db import session
    from app.security.auth import LOCAL_SUBJECT

    with session(LOCAL_SUBJECT) as (conn, _):
        conn.execute("update tickets set status='open' where id=%s", (tid,))
    info = api.post(
        "/api/v1/tickets/" + tid + "/resolve",
        json={
            "developer_id": dev["id"],
            "root_cause": "slow scan",
            "technical_explanation": "Full table scan",
            "resolution_description": "Added index for slow dashboard",
            "changed_components": ["orders"],
            "testing_evidence": "benchmark",
        },
    ).json()
    assert not info["verified"]
    url = "/api/v1/resolutions/" + info["id"]
    assert api.post(url + "/confirm").status_code == 404
    assert not any(
        d["category"] == "resolution"
        for d in api.get("/api/v1/clients/" + ids["client_id"] + "/memory").json()["documents"]
    )
    assert api.post(url + "/verify", json={"verification_source": "load test"}).json()["verified"]
    newer = api.post(
        "/api/v1/tickets/" + tid + "/resolve",
        json={
            "developer_id": dev["id"],
            "root_cause": "slow scan",
            "technical_explanation": "Another table scan",
            "resolution_description": "Optimized slow dashboard query",
            "changed_components": ["orders"],
            "testing_evidence": "benchmark",
        },
    ).json()
    latest = "/api/v1/resolutions/" + newer["id"]
    assert api.post(latest + "/verify", json={"verification_source": "final test"}).is_success
    assert api.post(url + "/confirm").status_code == 409
    assert api.get("/api/v1/tickets/" + tid).json()["status"] == "verified"
    assert api.post(latest + "/confirm").json()["client_confirmed"]
    base = "/api/v1/clients/" + ids["client_id"] + "/memory"
    share = {
        "feedback_id": api.get("/api/v1/tickets/" + tid).json()["feedback_id"],
        "category": "shared",
        "resolution_id": newer["id"],
        "reviewed": True,
        "content": "Check query plans before applying a dashboard index.",
    }
    assert api.post(base + "/notes", json={**share, "reviewed": False}).status_code == 409
    assert (
        api.post(base + "/notes", json={**share, "content": "Email test@example.test"}).status_code
        == 422
    )
    assert api.post(base + "/notes", json=share).is_success
    assert api.post(base + "/sync").is_success
    body = {"project_id": ids["project_id"], "query": "dashboard index"}
    rows = api.post(base + "/recall", json={**body, "shared": True}).json()["documents"]
    assert any(x["content"] == share["content"] for x in rows)
    assert all("feedback_id" not in x and x["category"] == "shared" for x in rows)
    assert not any(
        x["category"] == "shared" for x in api.post(base + "/recall", json=body).json()["documents"]
    )
    fid = share["feedback_id"]
    retry = api.post(f"/api/v1/feedback/{fid}/process", json={}).json()
    assert api.get("/api/v1/agent-runs/" + retry["id"]).json()["execution_status"] == "complete"
    assert api.get(f"/api/v1/feedback/{fid}").json()["processing_status"] == "resolved"
    x = submit("Dashboard loads slowly again")["decisions"][0]
    assert x["recurrence"]["kind"] == "possible regression"
    assert newer["id"] in x["developers"][0]["resolutions"]


def test_missing_cli_and_late_response(api, monkeypatch):
    import subprocess

    from app.repositories.db import session
    from app.security.auth import LOCAL_SUBJECT

    monkeypatch.setattr(
        cfg, "github_organization_id", api.get("/api/v1/me").json()["organization_id"]
    )
    monkeypatch.setattr(cfg, "github_repository", "team/sandbox")
    monkeypatch.setattr(cfg, "github_use_cli", True)
    monkeypatch.setattr(
        GitHub, "inspect", lambda self: {"repository": self.repo, "collaborators": ["demo"]}
    )
    monkeypatch.setattr(triage, "extract", lambda _: ([issue], 30))
    assert api.post(
        "/api/v1/integrations/github/connect", json={"repository": "team/sandbox"}
    ).is_success
    f = api.post(
        "/api/v1/feedback",
        json={**records(api), "original_content": "Slow dashboard", "confirmed": True},
    ).json()
    job = api.post("/api/v1/feedback/" + f["id"] + "/process", json={}).json()
    tid = api.get("/api/v1/agent-runs/" + job["id"]).json()["result"]["ticket_ids"][0]
    url = "/api/v1/tickets/" + tid
    approval = {"approved": True, "preview": api.get(url).json()["preview"], "assignee": "demo"}

    def missing(*args, **kwargs):
        raise FileNotFoundError()

    monkeypatch.setattr(subprocess, "run", missing)
    assert api.post(url + "/approve", json=approval).status_code == 503
    draft = api.get(url).json()
    assert draft["status"] == "draft" and not draft["approved_by"]

    def late(self, t, owner):
        assert owner == "demo"
        with session(LOCAL_SUBJECT) as (db, _):
            db.execute(
                "update tickets set status='verified',github_id=%s where id=%s",
                (t["id"].int % 10**16, tid),
            )
        return {
            "id": 1,
            "number": 1,
            "html_url": "https://github.com/team/sandbox/issues/1",
            "state": "open",
        }

    monkeypatch.setattr(GitHub, "create", late)
    assert api.post(url + "/approve", json=approval).json()["status"] == "verified"
