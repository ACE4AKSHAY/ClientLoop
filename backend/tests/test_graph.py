from test_intake import records

from app.agents.developer_matching.rank import rank
from app.agents.prioritization.rules import assess
from app.agents.recurrence.score import analyze
from app.workflows.graphs import triage

issue = {
    "category": "bug",
    "summary": "Slow dashboard",
    "description": "Slow dashboard",
    "feature": "dashboard",
    "subcategory": "performance",
    "symptoms": ["slow loads"],
    "reproduction": [],
    "expected": None,
    "severity": "medium",
    "urgency": "low",
    "confidence": 0.9,
    "review": False,
    "commitments": [],
}


def test_facts():
    docs = [
        {
            "feedback_id": 1,
            "category": "resolution",
            "source_id": "r",
            "content": "Dashboard loading slowly",
            "metadata": {"feature": "dashboard", "developer_id": "1"},
        }
    ]
    rec = analyze(issue, "Slow dashboard", docs)
    assert rec["kind"] == "possible regression"
    assert assess(issue, rec)["level"] == "high"
    dev = {
        "name": "Rahul",
        "id": "1",
        "active_status": True,
        "available": True,
        "workload": 1,
        "skills": ["performance"],
        "repo_owner": False,
        "github_username": None,
    }
    assert rank(issue, [dev], docs, rec)[0]["resolutions"] == ["r"]
    assert not rank(issue, [{**dev, "available": False}], docs, rec)
    assert analyze({**issue, "summary": "Wrong dashboard color"}, "color", docs)["kind"] == "new"


def test_flow(api, monkeypatch):
    ids = records(api)
    f = api.post(
        "/api/v1/feedback", json={**ids, "original_content": "dashboard slow", "confirmed": True}
    ).json()
    monkeypatch.setattr(triage, "extract", lambda content: ([issue], 50))

    def execute(payload):
        r = api.post("/api/v1/feedback/" + f["id"] + "/process", json=payload)
        assert r.status_code == 202
        job = api.get("/api/v1/agent-runs/" + r.json()["id"]).json()
        assert job["execution_status"] == "complete", job
        return job

    off = execute({"memory": False})
    assert [e["stage"] for e in off["events"]] == ["validate", "extract", "assess", "draft"]
    assert not api.get("/api/v1/clients/" + ids["client_id"] + "/memory").json()["documents"]
    pair = execute({"compare": True})
    assert pair["result"]["off"]["decisions"] == pair["result"]["decisions"]
    assert not pair["result"]["ticket_ids"]
    assert execute({})["result"]["ticket_ids"] == off["result"]["ticket_ids"]
