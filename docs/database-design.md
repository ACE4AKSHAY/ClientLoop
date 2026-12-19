# Database design

Migration `20261219172609_workspace_provider_credentials.sql` adds the private `clientloop.provider_credentials` table. Each organization has at most one AI slot and one Hindsight slot. The provider and encrypted bytes are separate from generic organization settings. Removing a key clears the ciphertext and leaves a marker so future requests cannot inherit a server key. No keys are seeded or copied from the environment. See [the credential access rules](security.md#provider-credentials).

SQL migrations live in database/migrations. The application uses a private clientloop schema and the limited clientloop_app role. Never run the web app as the schema owner. The migration manager is separate.

Organizations own members, clients, projects and developers. The authenticated subject selects one membership. A transaction-local organization ID scopes reads and writes through row-level policies. Composite foreign keys protect client/project and parent/child links. Feedback text is immutable to the service role. Runs store decisions, evidence references and events. Tickets refer to individual extracted issues and have separate assignments, synchronization and resolution histories. Memories track a source document, time, category and retention state. Audit events are append-only to the app.

A Supabase user requires a matching users.auth_user_id. Operators can assign a team membership before the first login. Optional GitHub signup creates a new personal organization only for an account without a membership. The API login is trusted to establish transaction settings and must never be placed on the client.

Migration 20261219161520 adds a unique, nullable personal_owner to organizations. Existing teams and demo organizations keep a null owner. Restricted insert grants and row policies bind new admin membership to the authenticated subject and that subject's new organization. The API cannot change an owner. Both inserts run inside one savepoint. Concurrent sign-ins that lose a unique constraint race roll back the new organization and reread the winning membership.

Migration 20261217044600 adds a per-attempt ID, GitHub author ID and start time to tickets. It leaves existing linked GitHub issues intact. Apply all migrations in order before starting the new API.

Migration 20261217045100 adds entered_at for manual commitments and may_be_remote for memory documents. The backfill uses recorded manual creation events and marks previously retained or failed deliveries.

Migration 20261217123500 marks every remaining pre-upgrade document as possibly remote. An early worker could stop after Hindsight accepted a document while PostgreSQL still showed it as pending. A later edit or provider change could also obscure delivery. The migration preserves content, status and the default of false for new rows. It sends no data to Hindsight.

Record replacement fixes using the database clock after locking the ticket. Both the confirmation check and the ticket view use the same resolution ordering.
