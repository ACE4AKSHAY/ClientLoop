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
