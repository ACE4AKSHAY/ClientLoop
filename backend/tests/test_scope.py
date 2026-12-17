from uuid import uuid4

import psycopg
import pytest

from app.repositories.db import session


def test_member_and_auth(api):
    assert api.get("/health").json() == {"status": "ok"}
    assert api.get("/api/v1/me").json()["role"] == "admin"
    assert api.get("/api/v1/me", headers={"Authorization": "Bearer invalid"}).status_code == 401
    assert "password" not in api.get("/api/v1/config").text


def test_scope(api, seed, db):
    conn, actor = db
    with session(seed) as (other, second):
        assert second.organization_id != actor.organization_id
        assert not other.execute(
            "select * from organizations where id=%s", (actor.organization_id,)
        ).fetchall()
        assert not conn.execute("select * from users where id=%s", (second.id,)).fetchall()
        with pytest.raises(psycopg.errors.InsufficientPrivilege), other.transaction():
            other.execute(
                "insert into clients(organization_id,name,industry) values (%s,'Forbidden','Test')",
                (actor.organization_id,),
            )
    assert not conn.execute("select * from clients where id=%s", (uuid4(),)).fetchall()
