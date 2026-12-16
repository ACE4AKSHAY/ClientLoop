# ClientLoop delivery log

Baseline 1e60b91. Track work on develop. The teammate's main branch is the upstream source. See docs/product-requirements.md for phase gates.

* Audit complete. Preserved the existing package tree and contributor credits. Added the architecture, risk register and branch plan in docs. Supabase project created, database confirmed empty before migration. No live application evidence yet.

* Foundation • database/migrations, scripts/migrate.py, backend/app and workflow. Applied core SQL locally twice and once in hosted Supabase (18 app tables, no security advisor findings). Ruff and two authentication and RLS tests passed on a separate PostgreSQL database. Supabase OAuth still needs provider setup.

* Intake • schemas/intake, endpoints/intake and agents/extraction. Five tests passed. A real Groq extraction classified the dashboard bug but initially missed a promise. Clarified the quote instruction and verified one commitment on a repeat run. Browser inbox follows on the dashboard branch.

* Memory • memory/service, memory/hindsight and API. Seven tests passed. Live synthetic Hindsight retain, recall and reflection returned matching document IDs. Removed the document and temporary bank. First two branches passed GitHub CI. Retention is independent of ticket publication.

* Workflow • workflows, agents, runs endpoint. Nine tests passed including decision rules, memory-off path, repeated processing and paired extraction. The timing and scoring assumptions are documented in docs/agent-workflow.md.

* GitHub • integration client, ticket endpoints, local seed. Ten tests passed. Fixed cold-bank retrieval and UUID redaction during live QA. The real API created issue #1 on ACE4AKSHAY/ClientLoop. A second approval returned the same ID and sync confirmed open with one remote issue. Synthetic Rahul has no GitHub identity, so issue #1 was left unassigned.

* Client intelligence • outcomes, settings, seed and tests. Eleven tests passed including future recall and confirmation gates. Live demo retained Rahul’s verified fix, then the fifth report returned two matching complaints, one resolution and a possible regression. One paired run used 1,264 shared tokens and returned 0 versus 5 documents. Both recommended high priority and Rahul, with ranking confidence 0.51 versus 0.97. This is an example, not a benchmark.

* Dashboard • apps/web and browser CI. Production build, three Vitest checks and a real Playwright run passed with a separate local database, local lexical memory and live Groq. Checked desktop 1536x1024, 1366x900 and mobile 390x844. Verified navigation, evidence, creation, intake, draft, filtering and timeline. Cloud login still needs OAuth configuration.
