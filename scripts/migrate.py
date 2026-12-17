"""One-shot migrator. Use administrative credentials during provisioning only."""

import os
from hashlib import sha256
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict

root = Path(__file__).resolve().parents[1]
load_dotenv(root / ".env")


def migrate():
    with psycopg.connect(os.environ["MIGRATION_DATABASE_URL"]) as db:
        db.execute("create schema if not exists clientloop")
        db.execute(
            "create table if not exists clientloop.migrations (name text primary key,digest text not null)"
        )
        db.execute("alter table clientloop.migrations enable row level security")
        for path in sorted((root / "database/migrations").glob("*.sql")):
            src = path.read_text(encoding="utf8")
            digest = sha256(src.encode()).hexdigest()
            row = db.execute(
                "select digest from clientloop.migrations where name=%s", (path.name,)
            ).fetchone()
            if row:
                if row[0] != digest:
                    raise ValueError(f"Migration changed after applying: {path.name}")
                continue
            db.execute(src)
            db.execute("insert into clientloop.migrations values (%s,%s)", (path.name, digest))
            print("Applied", path.name)
        if os.getenv("APP_MODE") == "local":
            cfg = conninfo_to_dict(os.environ["DATABASE_URL"])
            if (
                cfg["host"] not in ("localhost", "127.0.0.1", "db")
                or cfg["user"] != "clientloop_app"
                or db.info.host != cfg["host"]
            ):
                raise ValueError("Only provision local database roles on the local database.")
            db.execute(
                sql.SQL("alter role clientloop_app password {}").format(
                    sql.Literal(cfg["password"])
                )
            )


if __name__ == "__main__":
    migrate()
