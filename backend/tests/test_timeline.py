from datetime import UTC, datetime, timedelta

from test_graph import issue
from test_intake import records

from app.agents.recurrence.score import analyze
from app.workflows.graphs import triage


def test_verbatim_categories_and_review(api, monkeypatch):
    ids = records(api)
    text = "Prefer short updates. Orders must load quickly. We agreed on a dashboard index."
    row = api.post(
        "/api/v1/feedback", json={**ids, "original_content": text, "confirmed": True}
    ).json()
    base = "/api/v1/clients/" + ids["client_id"] + "/memory"
    payload = {
        **issue,
        "preferences": ["Prefer short updates", "A fabricated preference"],
        "requirements": ["Orders must load quickly"],
        "decisions": ["We agreed on a dashboard index"],
    }
    monkeypatch.setattr(triage, "extract", lambda _: ([payload], 19))
    job = api.post("/api/v1/feedback/" + row["id"] + "/process", json={}).json()
    assert api.get("/api/v1/agent-runs/" + job["id"]).json()["execution_status"] == "complete"
    docs = api.get(base).json()["documents"]
    assert {d["category"] for d in docs} == {"feedback", "preference", "requirement", "decision"}
    assert all("fabricated" not in d["content"] for d in docs)
    edit = {
        "feedback_id": row["id"],
        "category": "requirement",
        "reviewed": True,
        "content": "Inferred requirement",
    }
    assert api.post(base + "/notes", json=edit).status_code == 422
    assert api.post(
        base + "/notes", json={**edit, "content": "Orders must load quickly."}
    ).is_success
    other = records(api)
    assert (
        api.post("/api/v1/clients/" + other["client_id"] + "/memory/notes", json=edit).status_code
        == 404
    )


def test_old_report_excludes_later_records(api, monkeypatch):
    ids = records(api)
    monkeypatch.setattr(triage, "extract", lambda _: ([issue], 20))

    def new(text):
        return api.post(
            "/api/v1/feedback", json={**ids, "confirmed": True, "original_content": text}
        ).json()["id"]

    def compare(fid):
        job = api.post(f"/api/v1/feedback/{fid}/process", json={"compare": True}).json()
        return api.get("/api/v1/agent-runs/" + job["id"]).json()["result"]

    old, later = new("My dashboard is slow"), new("The dashboard is still slow")
    assert compare(later)["retention"]["saved"] == 1
    assert compare(old)["evidence"] == []
    assert compare(later)["evidence"][0]["feedback_id"] == old


def test_reopened_and_unrelated_symptoms():
    now = datetime.now(UTC)
    d = {
        "category": "feedback",
        "feedback_id": "old",
        "source_id": "old",
        "content": "dashboard slow",
        "occurred_at": now - timedelta(days=1),
        "metadata": {"reopened": True, "status": "open", "feature": "dashboard"},
    }
    assert analyze(issue, "Slow dashboard", [d], reported_at=now)["kind"] == "reopened"
    assert (
        analyze({**issue, "summary": "Wrong dashboard color"}, "Wrong color", [d], reported_at=now)[
            "kind"
        ]
        == "new"
    )
