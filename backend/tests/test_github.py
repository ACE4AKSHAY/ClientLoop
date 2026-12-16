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
    payload = {"approved": True, "reviewed": True}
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
