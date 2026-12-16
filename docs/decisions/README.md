# Design decisions

1. A modular monolith lets the team trace one report without maintaining separate services. FastAPI background tasks return a pollable run ID.
2. PostgreSQL owns actions and verification. A retrieved statement can influence the ticket only when it maps back to an authorized source.
3. A single constrained extraction is shared across both decisions. This keeps the comparison reproducible and minimizes free-tier use. No second model router or vector database is needed.
4. GitHub approval is a separate API transaction. Idempotency takes precedence over blindly retrying an ambiguous create request.
5. Scripts use one authoritative SQL directory. Earlier Alembic and hook placeholders contained no implementation. The current checks run through CI.
