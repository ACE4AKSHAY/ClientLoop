import os
from pathlib import Path
from uuid import uuid4

import httpx
import psycopg
import pytest
from dotenv import load_dotenv
from fastapi.testclient import TestClient

from app.core.config import cfg
from app.main import app
from app.repositories.db import session
from app.security.auth import LOCAL_SUBJECT

load_dotenv(Path(__file__).resolve().parents[2] / ".env")


@pytest.fixture(scope="session")
def seed():
    if cfg.app_mode != "local" or not os.getenv("MIGRATION_DATABASE_URL"):
        pytest.fail("Use a local test DB")
    with psycopg.connect(os.environ["MIGRATION_DATABASE_URL"]) as db:
        if db.info.host not in ("localhost", "127.0.0.1", "db"):
            pytest.fail("Local DB required")
        db.execute("set local search_path=clientloop,pg_catalog")
        for subject in (LOCAL_SUBJECT, uuid4()):
            org = uuid4()
            if db.execute("select 1 from users where auth_user_id=%s", (subject,)).fetchone():
                continue
            db.execute("insert into organizations(id,name) values (%s,'Demo')", (org,))
            db.execute(
                "insert into users(organization_id,auth_user_id,name,email,role) values(%s,%s,'Demo admin','demo@example.test','admin')",
                (org, subject),
            )
    return subject


@pytest.fixture(scope="session")
def api(seed):
    with TestClient(app) as c:
        r = c.post("/api/v1/login", json={"password": cfg.local_password})
        c.headers["Authorization"] = "Bearer " + r.json()["access_token"]
        yield c


@pytest.fixture(autouse=True)
def providers(monkeypatch):
    monkeypatch.setattr(cfg, "memory_provider", "local")
    monkeypatch.setattr(cfg, "local_github_id", "")
    monkeypatch.setattr(cfg, "github_workspace_signup", False)
    monkeypatch.setattr(cfg, "groq_api_key", "")
    monkeypatch.setattr(cfg, "github_use_cli", False)
    monkeypatch.setattr(cfg, "github_token", "")


@pytest.fixture
def db(api):
    with session(LOCAL_SUBJECT) as (conn, actor):
        yield conn, actor


@pytest.fixture
def github(monkeypatch):
    identities = {}

    def register(login, subject=None):
        subject = str(subject or uuid4())
        identities[login] = {
            "id": subject,
            "email": f"{login}@example.test",
            "email_confirmed_at": "2026-01-01T00:00:00Z",
            "identities": [
                {
                    "provider": "github",
                    "provider_id": str(100 + len(identities)),
                    "user_id": subject,
                    "identity_data": {"user_name": login},
                }
            ],
        }
        return {"Authorization": "Bearer " + login}, identities[login]

    def verify(url, headers, **kwargs):
        user = identities.get(headers["Authorization"].split()[-1])
        return httpx.Response(200, json=user) if user else httpx.Response(401)

    monkeypatch.setattr(httpx, "get", verify)
    monkeypatch.setattr(cfg, "supabase_url", "https://example.test")
    monkeypatch.setattr(cfg, "supabase_publishable_key", "sb_publishable_test")
    return register
