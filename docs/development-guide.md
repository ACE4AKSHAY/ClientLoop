# Development guide

1. Read the status and the relevant contract. Run git status and inspect both remotes. A fork should use origin for personal pushes and upstream for the team repository.
2. Start from current develop. Create feature/<short-name> for a normal change or experiment/<name> for a trial. Keep unrelated edits separate.
3. Keep the domain rule in agents or services. Use a FastAPI dependency for authorization and a bound query inside its scoped transaction. Expose new tables only through explicit policies and documented migration files.
4. Add focused checks and run docs/testing.md. Use a fixture for provider failures and record real external checks separately. Never submit private inputs or keys in reports.
5. Update the affected docs and PROJECT_STATUS.md. Open a pull request and preserve the feature branch until review. Merge into develop after checks. Release a tested snapshot to main.

## Layout

* apps/web/src/features groups React screens by job. app/router.jsx maps URL routes. hooks/workspace.js owns the active workspace and asynchronous record loading.
* backend/app/api/v1/endpoints parses input. repositories/db.py scopes transactions. security/auth.py validates sign-in. core/config.py reads server settings.
* backend/app/workflows contains graph, state and nodes. agents contains deterministic decision rules and one constrained model call. memory contains service policy and the Hindsight client. integrations/github handles transport.
* database/migrations is the only schema history. database/seed contains the opt-in demo. scripts contains repeatable local utilities.

## Updating dependencies

Edit backend/requirements.in and regenerate requirements.txt with uv pip compile --python-version 3.12 --universal backend/requirements.in -o backend/requirements.txt. Use npm install --save-exact inside apps/web for intentional package changes. Review lockfile diffs and run both CI workflows.

## CI maintenance

The workflows pin GitHub-maintained checkout, setup-python and setup-node actions by commit, with each release tag alongside. When updating, verify the commit and runtime in the action's release, then run both workflows on a branch. Tests have read-only repository access and no need for persisted checkout credentials. The app still uses Python 3.12 and Node 22 in CI.
