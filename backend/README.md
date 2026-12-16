# ClientLoop API

Python 3.12. Run commands from the repository root unless noted.

    python -m pip install -r backend/requirements.txt
    python scripts/migrate.py
    python scripts/seed.py
    python -m uvicorn app.main:app --app-dir backend

Use a local .env created as described in the root README. Seeding is for a local demo only. Open /docs on the API for the generated request and response schemas. Tests require a separate PostgreSQL database. See docs/testing.md.
