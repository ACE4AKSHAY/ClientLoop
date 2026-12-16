# Data lifecycle

The versioned SQL files here are authoritative. For hosted Supabase, apply each file once through the migration tool. For a fresh local PostgreSQL database, use scripts/migrate.py. The local runner checks migration digests and provisions the restricted login. Avoid mixing runners on the same database.

The local fixture is opt-in via scripts/seed.py. It contains three fictional clients, four developers, seven reports, one commitment and two verified outcomes. The fifth Cedar report is deliberately left unprocessed. Historical memory records start pending and require Sync pending before a fresh comparison.

Indexes, row policies and tenant relationships are documented in docs/database-design.md.
