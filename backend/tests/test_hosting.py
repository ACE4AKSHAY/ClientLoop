"""Test hosting requirements without connecting to an external service."""

import psycopg
import pytest
from cryptography.fernet import Fernet
from pydantic import SecretStr

from app.core.config import cfg
from app.main import check_hosted_settings, check_schema


def test_personal_server_needs_storage_and_exact_frontend(monkeypatch):
    monkeypatch.setattr(cfg, "app_mode", "supabase")
    monkeypatch.setattr(cfg, "github_workspace_signup", True)
    monkeypatch.setattr(cfg, "workspace_encryption_key", SecretStr(""))
    for origin in (
        "http://localhost:5173",
        "https://app.test/",
        "https://app.test/demo",
        "https://*.test",
        "https://user@app.test",
    ):
        monkeypatch.setattr(cfg, "allowed_origin", origin)
        with pytest.raises(RuntimeError, match="ALLOWED_ORIGIN"):
            check_hosted_settings()
    monkeypatch.setattr(cfg, "allowed_origin", "https://app.test")
    with pytest.raises(RuntimeError, match="WORKSPACE_ENCRYPTION_KEY"):
        check_hosted_settings()
    monkeypatch.setattr(cfg, "workspace_encryption_key", SecretStr(Fernet.generate_key().decode()))
    check_hosted_settings()


def test_api_rejects_incomplete_schema():
    class BeforeProviderKeys:
        def execute(self, query):
            if "provider_credentials" in query:
                raise psycopg.errors.UndefinedTable()

    with pytest.raises(RuntimeError, match="migrations"):
        check_schema(BeforeProviderKeys())
