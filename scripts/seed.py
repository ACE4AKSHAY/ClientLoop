import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv

root = Path(__file__).resolve().parents[1]
load_dotenv(root / ".env")
if os.getenv("APP_MODE") != "local":
    raise SystemExit("Seed is local-only.")
with psycopg.connect(os.environ["MIGRATION_DATABASE_URL"]) as db:
    if db.info.host not in ("localhost", "127.0.0.1", "db"):
        raise SystemExit("Local database required")
    db.execute((root / "database/seed/demo.sql").read_text(encoding="utf8"))
    print("Synthetic demo data ready.")
