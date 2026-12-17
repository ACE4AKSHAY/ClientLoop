import pytest
from fastapi import HTTPException
from test_intake import records

from app.core.config import cfg
from app.memory import service
from app.memory.hindsight.client import Hindsight


def test_scope_and_delete(api, db, monkeypatch):
    conn, _ = db
    first, other = records(api), records(api)
    f = api.post(
        "/api/v1/feedback", json={**first, "original_content": "slow dashboard", "confirmed": True}
    ).json()
    row = conn.execute("select * from feedback where id=%s", (f["id"],)).fetchone()
    doc = service.stage(conn, row, "feedback", row["id"], "slow dashboard", {})
    assert service.sync(conn, row["client_id"])["saved"] == 1
    assert (
        service.recall(conn, row["client_id"], row["project_id"], "dashboard")[0][0]["source_id"]
        == row["id"]
    )
    assert not service.recall(conn, row["client_id"], row["project_id"], "dashboard", row["id"])[0]
    monkeypatch.setattr(cfg, "memory_provider", "hindsight")
    monkeypatch.setattr(cfg, "hindsight_api_key", "unit")
    monkeypatch.setattr(Hindsight, "query", lambda *args: ([{"document_id": str(doc["id"])}], None))
    conn.execute("update memories set status='retained' where id=%s", (doc["id"],))
    assert not service.recall(conn, other["client_id"], other["project_id"], "dashboard")[0]
    monkeypatch.setattr(Hindsight, "remove", lambda *args: None)
    service.forget(conn, row["client_id"], doc["id"])
    assert not service.recall(conn, row["client_id"], row["project_id"], "dashboard")[0]


def test_disabled(api, db):
    conn, _ = db
    ids = records(api)
    api.patch("/api/v1/clients/" + ids["client_id"] + "/memory/settings", json={"enabled": False})
    with pytest.raises(HTTPException):
        service.recall(conn, ids["client_id"], ids["project_id"], "test")


def test_reflect_needs_every_source(api, db, monkeypatch):
    conn, _ = db
    ids = records(api)
    f = api.post(
        "/api/v1/feedback", json={**ids, "original_content": "Slow checkout", "confirmed": True}
    ).json()
    row = conn.execute("select * from feedback where id=%s", (f["id"],)).fetchone()
    doc = service.stage(conn, row, "feedback", row["id"], "Slow checkout", {})
    monkeypatch.setattr(cfg, "memory_provider", "hindsight")
    monkeypatch.setattr(cfg, "hindsight_api_key", "unit")
    conn.execute("update memories set status='retained' where id=%s", (doc["id"],))
    known = {"document_id": str(doc["id"])}
    for extra in ({}, {"document_id": "invalid"}, None, known):
        monkeypatch.setattr(
            Hindsight, "query", lambda *args, extra=extra: ([known, extra], "Summary")
        )
        docs, answer = service.recall(
            conn, ids["client_id"], ids["project_id"], "checkout", reflect=True
        )
        assert [d["id"] for d in docs] == [doc["id"]]
        assert answer == ("Summary" if extra == known else None)


def test_disabled_policy_stops_shared_lookup(api, monkeypatch):
    ids = records(api)
    base = "/api/v1/clients/" + ids["client_id"] + "/memory"
    api.patch(base + "/settings", json={"enabled": False}).raise_for_status()
    monkeypatch.setattr(service, "shared", lambda *args: pytest.fail("No lookup while disabled"))
    r = api.post(
        base + "/recall", json={"project_id": ids["project_id"], "query": "orders", "shared": True}
    )
    assert r.status_code == 409


def test_hindsight_requests_source_backed_reflections(monkeypatch):
    monkeypatch.setattr(cfg, "hindsight_api_key", "unit")
    provider = Hindsight("test")
    sources = {"memories": [{"document_id": "source"}]}

    def reflect(path, payload):
        assert path == "/reflect"
        assert payload["fact_types"] == ["world", "experience"]
        assert payload["exclude_mental_models"]
        assert payload["include"] == {"facts": {}}
        assert payload["tags"] == ["project:test"] and payload["tags_match"] == "all_strict"
        return {"based_on": sources, "text": "Advisory summary"}

    monkeypatch.setattr(provider, "call", reflect)
    assert provider.query("test", "tickets", True) == (sources["memories"], "Advisory summary")
    for field in ("directives", "mental_models"):
        sources[field] = [{"id": "untracked"}]
        assert provider.query("test", "tickets", True) == (sources["memories"], None)
        del sources[field]
