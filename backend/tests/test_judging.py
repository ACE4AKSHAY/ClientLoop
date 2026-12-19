"""Hosted demo policy with real database scopes and simulated external services."""

import os
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

import httpx
import psycopg
import pytest
from pydantic import ValidationError
from test_graph import issue

from app.core.config import Config, cfg
from app.memory.hindsight.client import Hindsight
from app.security.auth import LOCAL_SUBJECT
from app.workflows.graphs import triage


def test_judging_fixture_is_isolated_and_repeatable(api):
    sql = (Path(__file__).resolve().parents[2] / "database/seed/judging.sql").read_text("utf8")
    # A reused test database may already contain a panel from another test.
    marker = "test-" + uuid4().hex
    sql = sql.replace("cedar-judge-v1", marker)
    with (
        psycopg.connect(os.environ["MIGRATION_DATABASE_URL"]) as db,
        db.transaction(force_rollback=True),
    ):
        db.execute(sql)
        db.execute(sql)
        [(org,)] = db.execute(
            "select id from clientloop.organizations where settings->>'fixture'=%s", (marker,)
        ).fetchall()
        assert str(org) != api.get("/api/v1/me").json()["organization_id"]
        assert db.execute(
            "select count(*) from clientloop.feedback where organization_id=%s and source='synthetic'",
            (org,),
        ).fetchone() == (6,)
        assert db.execute(
            """select count(*), count(*) filter (where category='resolution')
            from clientloop.memories where organization_id=%s and status='pending'""",
            (org,),
        ).fetchone() == (7, 2)


def test_judge_config_requires_complete_hosted_settings():
    options = {
        "_env_file": None,
        "database_url": "unused",
        "judge_organization_id": uuid4(),
        "judge_access_until": "2030-01-01T12:00:00Z",
        "groq_api_key": "test-provider-value",
        "hindsight_api_key": "test-memory-value",
    }
    assert (
        Config(**options, app_mode="supabase", memory_provider="hindsight").judge_action_limit == 20
    )
    for override in (
        {"judge_access_until": None},
        {"judge_access_until": "2030-01-01T12:00:00"},
        {"judge_organization_id": None},
        {"app_mode": "local"},
        {"memory_provider": "local"},
        {"groq_api_key": ""},
        {"hindsight_api_key": ""},
        {"judge_action_limit": 0},
        {"github_workspace_signup": True},
    ):
        with pytest.raises(ValidationError) as err:
            Config(
                **{**options, "app_mode": "supabase", "memory_provider": "hindsight", **override}
            )
        assert "test-provider-value" not in str(err.value)


@pytest.fixture
def panel(api, monkeypatch):
    org, judge, staff, other = uuid4(), uuid4(), uuid4(), uuid4()
    other_org, cid, pid, fid, email = uuid4(), uuid4(), uuid4(), uuid4(), uuid4()
    with psycopg.connect(os.environ["MIGRATION_DATABASE_URL"]) as db:
        db.execute("set local search_path=clientloop,pg_catalog")
        db.execute(
            """insert into organizations(id,name,settings)
               values (%s,'Panel','{"fixture":"cedar-judge-v1"}'),(%s,'Other','{}')""",
            (org, other_org),
        )
        for subject, role, workspace in (
            (judge, "member", org),
            (staff, "admin", org),
            (other, "member", other_org),
        ):
            db.execute(
                """insert into users(id,organization_id,auth_user_id,name,email,role)
                values (%s,%s,%s,'Reviewer',%s,%s)""",
                (subject, workspace, subject, f"{subject}@example.test", role),
            )
        db.execute(
            "insert into clients(id,organization_id,name,industry) values (%s,%s,'Cedar','Retail')",
            (cid, org),
        )
        db.execute(
            "insert into memory_settings(organization_id,client_id) values (%s,%s)", (org, cid)
        )
        db.execute(
            "insert into projects(id,organization_id,client_id,name) values (%s,%s,%s,'Dashboard')",
            (pid, org, cid),
        )
        for key, source in ((fid, "synthetic"), (email, "email")):
            db.execute(
                """insert into feedback(id,organization_id,client_id,project_id,submitted_by,source,original_content)
                   values (%s,%s,%s,%s,%s,%s,'Dashboard is slow')""",
                (key, org, cid, pid, staff, source),
            )

    subjects = {
        "judge": judge,
        "staff": staff,
        "other": other,
        "unknown": uuid4(),
        "local": LOCAL_SUBJECT,
    }

    def verify(url, headers, **kwargs):
        sub = subjects.get(headers["Authorization"].split()[-1])
        return httpx.Response(200, json={"id": str(sub)}) if sub else httpx.Response(401)

    monkeypatch.setattr(httpx, "get", verify)
    monkeypatch.setattr(cfg, "app_mode", "supabase")
    monkeypatch.setattr(cfg, "judge_organization_id", org)
    monkeypatch.setattr(cfg, "judge_access_until", datetime.now(UTC) + timedelta(hours=1))
    monkeypatch.setattr(cfg, "judge_action_limit", 2)
    monkeypatch.setattr(cfg, "memory_provider", "hindsight")
    monkeypatch.setattr(cfg, "groq_api_key", "test-provider-value")
    monkeypatch.setattr(cfg, "hindsight_api_key", "test-memory-value")
    monkeypatch.setattr(triage, "extract", lambda content: ([issue], 50))
    monkeypatch.setattr(Hindsight, "retain", lambda *args: None)
    return {
        "process": f"/api/v1/feedback/{fid}/process",
        "email": f"/api/v1/feedback/{email}/process",
        "recall": f"/api/v1/clients/{cid}/memory/recall",
        "question": {"project_id": str(pid), "query": "Who fixed the dashboard?"},
    }


def auth(user="judge"):
    return {"Authorization": "Bearer " + user}


def test_access_is_invitation_only_and_expires(api, panel, monkeypatch):
    assert api.post("/api/v1/login", json={"password": "unused"}).status_code == 404
    for user, status in (
        ("invalid", 401),
        ("unknown", 403),
        ("other", 403),
        ("staff", 403),
        ("local", 403),
    ):
        assert api.get("/api/v1/workspace", headers=auth(user)).status_code == status
    for path in ("config", "workspace", "me"):
        result = api.get("/api/v1/" + path, headers=auth())
        assert result.status_code == 200
        assert cfg.groq_api_key not in result.text and cfg.hindsight_api_key not in result.text
    monkeypatch.setattr(cfg, "judge_access_until", datetime.now(UTC) - timedelta(seconds=1))
    for path in ("workspace", "me"):
        assert api.get("/api/v1/" + path, headers=auth()).status_code == 403
    assert api.post(panel["process"], headers=auth(), json={"compare": True}).status_code == 403


def test_demo_invitation_cannot_open_regular_app(api, panel, monkeypatch):
    monkeypatch.setattr(cfg, "judge_organization_id", None)
    monkeypatch.setattr(cfg, "judge_access_until", None)
    assert api.get("/api/v1/workspace", headers=auth()).status_code == 403
    user = api.get("/api/v1/me", headers=auth("other")).json()
    monkeypatch.setattr(cfg, "judge_organization_id", UUID(user["organization_id"]))
    monkeypatch.setattr(cfg, "judge_access_until", datetime.now(UTC) + timedelta(hours=1))
    assert api.get("/api/v1/workspace", headers=auth("other")).status_code == 403


def test_only_synthetic_comparisons_and_scoped_recall(api, panel, monkeypatch):
    for method, path in (
        ("POST", "feedback"),
        ("POST", "clients"),
        ("PATCH", "settings"),
        ("POST", "workspace"),
        ("PUT", "integrations/keys/ai"),
        ("DELETE", "integrations/keys/memory"),
        ("DELETE", "integrations/github"),
        ("POST", f"tickets/{uuid4()}/approve"),
    ):
        assert api.request(method, "/api/v1/" + path, json={}, headers=auth()).status_code == 403
    for path, data in (
        ("process", {}),
        ("email", {"compare": True}),
        ("recall", {**panel["question"], "reflect": True}),
        ("recall", {**panel["question"], "shared": True}),
    ):
        assert api.post(panel[path], json=data, headers=auth()).status_code == 403
    job = api.post(panel["process"], json={"compare": True}, headers=auth())
    assert job.status_code == 202
    saved = "/api/v1/agent-runs/" + job.json()["id"]
    run = api.get(saved, headers=auth()).json()
    assert run["execution_status"] == "complete" and run["result"]["ticket_ids"] == []

    def unavailable(*args):
        raise httpx.ReadTimeout("provider failed")

    monkeypatch.setattr(Hindsight, "query", unavailable)
    assert api.post(panel["recall"], json=panel["question"], headers=auth()).status_code == 502
    assert api.post(panel["process"], json={"compare": True}, headers=auth()).status_code == 429
    assert api.get(saved, headers=auth()).status_code == 200


def test_last_action_is_reserved_once(api, panel, monkeypatch):
    monkeypatch.setattr(cfg, "judge_action_limit", 1)

    def retrieve(_):
        return api.post(panel["recall"], json=panel["question"], headers=auth()).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(retrieve, range(2))) == [200, 429]
