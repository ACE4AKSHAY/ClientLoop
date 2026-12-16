# Tests and evaluation

Use Python 3.12 and Node 22.12+. API and browser tests create data. Point the test process at a separate disposable local PostgreSQL database. Generate a LOCAL_PASSWORD of at least 16 characters and use the restricted clientloop_app login. If sharing a PostgreSQL cluster with your local demo, use the same role password in both URLs. The local migration sets that role's password.

## Commands

Activate the environment and install the backend requirements. In a dedicated shell set DATABASE_URL and MIGRATION_DATABASE_URL for the disposable database and LOCAL_PASSWORD for the test process. Set APP_MODE to local. The CI workflows contain full isolated examples.

~~~powershell
python scripts/migrate.py
python scripts/seed.py
Set-Location backend
ruff check app tests
python -m pytest -q
Set-Location ../apps/web
npm ci
npm test
npm run build
npx playwright install chromium
npm run e2e
~~~

Playwright starts a temporary API on 8100 and previews the production build on 5174. Set LOOP_CHROME=chrome to use installed Chrome. The default browser test submits only synthetic data and never publishes. Set LOOP_LIVE=1 and configure GROQ_API_KEY to exercise real extraction. Browser tests use isolated local memory. Check Hindsight separately using the demo.

The Backend workflow also runs a Docker Compose smoke test on a fresh GitHub runner. It generates disposable settings, builds the image, migrates a new volume, seeds it and checks API health. Running the tests never requires access to a teammate's database or provider credentials.

## Recorded checks

* Local and hosted migrations created 18 application tables. The local migration and seed ran twice. The restricted hosted role connected through the Supabase session pooler. OAuth sign-in is a separate check.
* 17 Python tests covered membership, RLS, client/project validation, source integrity, strict extraction, decisions, retention retries, duplicate publication and reuse. Supabase session validation and GitHub recovery use test transports.
* Three Vitest tests passed. Chrome Playwright registered a client, project and developer, submitted synthetic feedback, ran Groq extraction, opened the issue preview and filtered the mobile inbox. Desktop and mobile were inspected at 1536 × 1024 and 390 × 844.
* A temporary live Hindsight bank returned matching source IDs on recall and reflection. The test document and bank were removed. One real synthetic GitHub issue was approved in a sandbox. A second approval returned its original ID. Sync confirmed open.

## Memory experiment

Run python scripts/evaluate.py against the running local demo after comparing Cedar's fifth report. The script reads the latest completed paired decision without new inference or publication.

One recorded run of openai/gpt-oss-120b used 1,291 shared Groq tokens and took 3,774 ms in total. Results can vary.

| Observation | Memory off | Memory on |
| --- | --- | --- |
| Classification | dashboard bug | dashboard bug |
| Documents | 0 | 5 |
| Matching reports | 0 | 2 |
| Verified fixes | 0 | 1 |
| Recurrence | New | Possible regression |
| Priority | Medium | High |
| Developer | Rahul | Rahul |
| Ranking score | 51% | 92% |
| Decision time | 1,468 ms | 3,737 ms |

The seed labels are explicit in scripts/evaluate.py. For the fifth Cedar report the expected sources are reports one and four, the fix for report one, the preference in message two and the promise in message three. The recorded comparison returned those five distinct category and source pairs, with no extra pair. The recurrence matcher selected both labelled reports and no unrelated reports. Both precision and recall were 1.0 on this one case. The category, confirmed client and project, and memory-on priority matched the fixture. Repeating migration and seeding twice on a separate empty database reproduced the medium-to-high change after a fresh live sync and comparison.

Both paths share one validated extraction. Ranking scores are heuristics. This one example cannot establish general accuracy or developer acceptance. Client selection is confirmed by a person. GitHub testing produced one issue from two approvals of the same ticket. This checks idempotence for one sequence. The token count excludes Hindsight's internal work and cannot establish dollar cost.
