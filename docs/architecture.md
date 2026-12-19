# ClientLoop architecture

A modular monolith keeps one source of truth for client history. React uses the versioned FastAPI server. Supabase Auth establishes who is signed in. Membership maps a validated subject to a workspace and role. The API scopes every transaction. PostgreSQL records intake, decisions, approvals and technical verification. Hindsight retrieves context across interactions.

1. Load the shared lists with GET /workspace, using one authenticated identity and one scoped database connection. Fetch detailed ticket bodies and extraction fields on demand. Authenticate and validate the selected client, project and optional contact.
2. Preserve original source text, enqueue a run and return its ID. Expose events for polling.
3. Use typed LangGraph nodes for extraction, recall, matching, priority, routing and draft generation. Reconcile source references with database records before using evidence.
4. Require explicit approval for GitHub writes. Persist the API result separately from retention.
5. Record developer resolution, technical verification and client confirmation independently. Retain proven outcomes for the next complaint.

## Dependencies and interfaces

| Boundary | Contract |
| --- | --- |
| Web | React, JavaScript, Vite, Tailwind CSS, Supabase JS. Only the URL and publishable key reach the browser. |
| HTTP | FastAPI, Pydantic, /api/v1, Bearer credentials. The browser never selects its authorization scope. |
| Data | psycopg with a restricted role, SQL migrations in database/migrations. PostgreSQL 17+. |
| Intelligence | LangGraph, Groq, OpenAI or OpenRouter strict JSON via HTTP, Hindsight v1 REST via HTTP. No additional embedding store. |
| Engineering | GitHub REST issue preview, approved creation, reconciliation, sync. |
| Verification | pytest, Vitest, Playwright, disposable PostgreSQL, separate live checks. |

Design tokens for the workspace use Inter, navy text on white, a pale sidebar, indigo actions, outline icons, a horizontal metric strip, a comparison banner, source-linked tables and an event list. Collapse navigation on narrow screens. All metrics come from workspace queries.
