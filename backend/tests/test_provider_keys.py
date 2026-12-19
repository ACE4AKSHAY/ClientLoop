"""Real workspace transactions. Only Supabase and provider transports are simulated."""

import json
import os
from uuid import UUID

import httpx
import psycopg
import pytest
from cryptography.fernet import Fernet
from pydantic import SecretStr
from test_graph import issue

from app.agents.extraction.service import Issue
from app.core.config import cfg
from app.repositories.db import session

ROOT = "/api/v1"
KEYS = ROOT + "/integrations/keys/"
WORKSPACE = ROOT + "/workspace"


@pytest.mark.parametrize("method", ["PUT", "DELETE"])
def test_provider_key_preflight_only_accepts_the_frontend(api, method):
    headers = {
        "Origin": cfg.allowed_origin,
        "Access-Control-Request-Method": method,
        "Access-Control-Request-Headers": "authorization,content-type",
    }
    response = api.options(KEYS + "ai", headers=headers)
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == cfg.allowed_origin
    assert method in response.headers["access-control-allow-methods"]
    headers["Origin"] = "https://unrelated.test"
    denied = api.options(KEYS + "ai", headers=headers)
    assert denied.status_code == 400
    assert "access-control-allow-origin" not in denied.headers


@pytest.fixture
def owner(api, github, monkeypatch):
    monkeypatch.setattr(cfg, "github_workspace_signup", True)
    monkeypatch.setattr(cfg, "workspace_encryption_key", SecretStr(Fernet.generate_key().decode()))
    monkeypatch.setattr(cfg, "groq_api_key", "operator-agent")
    monkeypatch.setattr(cfg, "hindsight_api_key", "operator-memory")
    headers, user = github("river")
    assert api.post(WORKSPACE, headers=headers, json={}).is_success
    return headers, UUID(user["id"])


def report(api, headers):
    def post(path, **data):
        return api.post(ROOT + path, headers=headers, json=data).raise_for_status().json()

    cid = post("/clients", name="Merchant", industry="Retail")["id"]
    pid = post("/projects", name="Orders", client_id=cid)["id"]
    fid = post(
        "/feedback",
        client_id=cid,
        project_id=pid,
        confirmed=True,
        original_content="The dashboard takes 15 seconds to load.",
    )["id"]
    return f"{ROOT}/feedback/{fid}/process", f"{ROOT}/clients/{cid}/memory", pid


def test_secrets_are_bound_to_workspace_and_never_returned(api, owner, github, monkeypatch):
    headers, uid = owner
    other, account = github("other")
    api.post(WORKSPACE, headers=other, json={}).raise_for_status()
    url = KEYS + "ai"
    key = "simulated-first-workspace-key"
    payload = {"provider": "groq", "key": key}
    assert api.put(url, json=payload).status_code == 403  # Password demo
    assert (
        api.put(url, headers=headers, json={**payload, "organization_id": "other"}).status_code
        == 422
    )
    assert api.put(url, headers=headers, json=payload).json() == {"saved": True}
    for path in (WORKSPACE, ROOT + "/settings", ROOT + "/audit-logs", ROOT + "/config"):
        result = api.get(path, headers=headers).raise_for_status()
        assert key not in result.text and "ciphertext" not in result.text
    assert (
        api.get(WORKSPACE, headers=other).json()["settings"]["providers"]["ai_source"] == "missing"
    )
    assert api.delete(url, headers=other).status_code == 404
    with session(uid) as (db, _):
        blob = db.execute("select ciphertext from provider_credentials").fetchone()["ciphertext"]
        assert key.encode() not in blob
    with session(UUID(account["id"])) as (db, actor):
        assert db.execute("select * from provider_credentials").fetchone() is None
        db.execute(
            """insert into provider_credentials values (%s,'ai','groq',%s)""",
            (actor.organization_id, blob),
        )
    process, _, _ = report(api, other)
    assert api.post(process, headers=other, json={"memory": False}).status_code == 503
    monkeypatch.setattr(cfg, "workspace_encryption_key", SecretStr(""))
    result = api.put(url, headers=headers, json=payload)
    assert result.status_code == 503 and key not in result.text
    assert api.delete(url, headers=headers).status_code == 200


def test_team_member_cannot_manage_credentials(api, owner, github):
    headers, uid = owner
    member, user = github("member")
    with session(uid) as (_, actor):
        org = actor.organization_id
    with psycopg.connect(os.environ["MIGRATION_DATABASE_URL"]) as db:
        db.execute(
            """insert into clientloop.users(organization_id,auth_user_id,name,email,role)
                      values (%s,%s,'Member',%s,'member')""",
            (org, user["id"], user["email"]),
        )
    data = {"provider": "groq", "key": "synthetic-test-key"}
    assert api.put(KEYS + "ai", headers=headers, json=data).is_success
    assert api.put(KEYS + "ai", headers=member, json=data).status_code == 403
    assert api.delete(KEYS + "ai", headers=member).status_code == 403
    status = api.get(WORKSPACE, headers=member).json()["settings"]["providers"]
    assert not status["editable"] and status["ai_source"] == "workspace"
    with session(UUID(user["id"])) as (db, _):
        assert db.execute("update provider_credentials set ciphertext=null").rowcount == 0
        with pytest.raises(psycopg.errors.InsufficientPrivilege), db.transaction():
            db.execute(
                "insert into provider_credentials values (%s,'memory','hindsight',null)", (org,)
            )


@pytest.mark.parametrize(
    ("provider", "host"),
    [("groq", "api.groq.com"), ("openai", "api.openai.com"), ("openrouter", "openrouter.ai")],
)
def test_live_paths_resolve_only_the_workspace_keys(api, owner, monkeypatch, provider, host):
    headers, _ = owner
    process, memory, pid = report(api, headers)
    monkeypatch.setattr(cfg, "memory_provider", "hindsight")
    monkeypatch.setattr(cfg, "hindsight_url", "https://operator.example.test")

    def put(slot, name, key):
        return api.put(KEYS + slot, headers=headers, json={"provider": name, "key": key})

    def run(**data):
        return api.post(process, headers=headers, json=data)

    assert run(memory=False).status_code == 409
    assert put("ai", "https://example.test", "synthetic-test-key").status_code == 422
    assert put("ai", "openai", "gsk_wrong_provider").status_code == 422
    assert put("ai", "groq", "sk-wrong-provider").status_code == 422
    assert put("ai", "openai", "sk-or-wrong-provider").status_code == 422
    assert put("ai", "openrouter", "sk-or-simulated").is_success
    assert put("memory", "hindsight", "bad\nheader-value").status_code == 422
    assert put("ai", provider, "temporary-key").is_success
    assert put("ai", provider, "private-model-key").is_success
    assert run(memory=True).status_code == 409
    calls = []

    def chat(url, headers, json, **kwargs):
        assert httpx.URL(url).host == host
        assert headers["Authorization"] == "Bearer private-model-key"
        assert ("reasoning_effort" in json) == (provider == "groq")
        assert json["response_format"]["json_schema"]["strict"]
        draft = {k: None for k in Issue.model_fields}
        draft.update(
            issue,
            suggested_priority="medium",
            preferences=[],
            requirements=[],
            decisions=[],
            references=[],
            developers=[],
            deadlines=[],
        )
        result = {"issues": [draft]}
        calls.append("extract")
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={
                "choices": [{"message": {"content": dumps(result)}}],
                "usage": {"total_tokens": 20},
            },
        )

    def remote(method, url, headers, **kwargs):
        assert httpx.URL(url).host == "api.hindsight.ai"
        assert headers["Authorization"] == "Bearer private-memory-key"
        calls.append(method + " " + url.split("/")[-1])
        return httpx.Response(
            200,
            request=httpx.Request(method, url),
            json={"success": True, "async": False, "results": []},
        )

    dumps = json.dumps
    monkeypatch.setattr(httpx, "post", chat)
    monkeypatch.setattr(httpx, "request", remote)

    def completed(response):
        rid = response.raise_for_status().json()["id"]
        job = api.get(ROOT + "/agent-runs/" + rid, headers=headers)
        assert "private-model-key" not in job.text and "private-memory-key" not in job.text
        assert job.json()["execution_status"] == "complete", job.json()["error_details"]
        return job.json()["result"]

    assert completed(run(memory=False))["provider"] == "off"
    assert calls == ["extract"]
    assert put("memory", "hindsight", "private-memory-key").is_success
    result = completed(run(memory=True, compare=True))
    assert result["provider"] == "hindsight" and result["ai_provider"] == provider
    assert calls[-1] == "POST memories"
    mid = api.get(memory, headers=headers).json()["documents"][0]["id"]
    data = {"query": "dashboard", "project_id": pid}
    assert api.post(memory + "/recall", headers=headers, json=data).is_success
    assert calls[-1] == "POST recall"
    assert api.delete(KEYS + "memory", headers=headers).is_success
    assert api.delete(memory + "/" + mid, headers=headers).status_code == 409
    assert put("memory", "hindsight", "private-memory-key").is_success
    assert api.delete(memory + "/" + mid, headers=headers).is_success
    assert calls[-1] == "DELETE " + mid
    assert api.delete(KEYS + "ai", headers=headers).is_success
    assert run(memory=False).status_code == 409
