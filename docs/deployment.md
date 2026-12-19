# Hosted deployment

For the invitation-only review, use the [judge API handoff](judge-access.md). It uses the normal GitHub sign-in and a separate synthetic workspace with a deadline and a shared action limit.

## Supabase

1. For an upgrade, stop old API workers and run the [legacy publication check](github-integration.md#upgrading-early-development-builds) before changing the schema. Apply outstanding files in database/migrations once in order, through `20261219172609_workspace_provider_credentials.sql`, before starting the API. Check access to the original Hindsight project before deleting any [pre-upgrade memory](memory-architecture.md#sync-and-deletion). Keep clientloop private and check row policies. Never use the migration role to run the API.
2. Provision a random password for clientloop_app through a trusted administrator connection. In Connect choose the session pooler for IPv4. Replace the default postgres username prefix with clientloop_app, retain the project suffix, URL-encode the password and use TLS. See [Supabase connections](https://supabase.com/docs/guides/database/connecting-to-postgres).
3. Register a GitHub OAuth app using the callback shown under Supabase Authentication → Sign In / Providers → GitHub. Save the client ID and secret in Supabase only. Enable the provider. Set Site URL and the exact frontend redirect. See [GitHub authentication](https://supabase.com/docs/guides/auth/social-sign-in/auth-github).
4. Choose the [signup policy](security.md#github-workspaces). For self-service, set `GITHUB_WORKSPACE_SIGNUP=true` on the backend and skip manual provisioning. The default requires an administrator to provision membership for the verified Auth UUID. For existing teams assign the membership before enabling self-service. The following template creates a new team with operator-supplied values.

~~~sql
with org as (
  insert into clientloop.organizations (name) values ('Your team') returning id
)
insert into clientloop.users (organization_id,auth_user_id,name,email,role)
select org.id, '<verified auth user UUID>'::uuid, '<name>', '<email>', 'admin' from org;
~~~

With signup off, a session without membership receives 403. Never trust profile metadata for access. Keep synthetic seeds local.

For a local OAuth rehearsal use [the optional local setup](security.md) with the loopback URL. Before launch, replace that Site URL with the team's HTTPS origin, review allowed redirects and remove local redirects from production. Do not set LOCAL_GITHUB_ID or LOCAL_PASSWORD on hosted services. The GitHub provider credential and issue-writing credential serve separate purposes.

## Workspace key storage

Use one stable `WORKSPACE_ENCRYPTION_KEY` per database and share it only with the API processes using that database. New local installations get a random key in the ignored root `.env` from `scripts/init_local.py`. For an existing installation, keep the current key if one exists. Otherwise, after installing `backend/requirements.txt`, run the following in a private terminal to generate a new value. Do not record the screen or save the output to logs.

~~~sh
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
~~~

1. Save the result in a secret manager. Locally, set it as `WORKSPACE_ENCRYPTION_KEY` in the ignored root `.env`. In hosting, use the backend service's secret environment settings. Never put it in Git, a frontend build variable or a database row.
2. For an existing local installation, install the new dependencies, run `python scripts/migrate.py` with the local database settings and restart Uvicorn. With Compose run `docker compose up -d --build api` so the migration and API containers use the new image. For a hosted migration use a trusted migration shell with `APP_MODE=supabase` and the owner's `MIGRATION_DATABASE_URL`. Keep that URL out of the running service.
3. Require HTTPS outside loopback. Disable request-body logging and recording of credential fields in monitoring, analytics and session replay. Use the same secret for restarts, scaling and recovery. The server needs it to decrypt saved keys. Without a valid key, saves and attempts to use encrypted credentials fail. A different valid key cannot read old ciphertext.
4. Back up the secret separately from the database. Test a restore on an isolated database. For a planned rotation, pause processing and arrange for each admin to re-enter both keys under the replacement secret, or migrate ciphertext under controlled maintenance. There is no automatic re-encryption. Restore the prior secret if it was changed accidentally.

## Render API

Use the repository's render.yaml blueprint or configure the service manually. Confirm the free plan and desired commit before deploying.

* Use Python 3.12 and install backend/requirements.txt with pip. Launch uvicorn as in the blueprint with Render's PORT variable. Use /health and a single process.
* Set APP_MODE=supabase, MEMORY_PROVIDER=hindsight and ALLOWED_ORIGIN to the exact Vercel origin without a trailing slash.
* Set `DATABASE_URL` for the restricted role, `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY` and `WORKSPACE_ENCRYPTION_KEY` on the service. Set `GITHUB_WORKSPACE_SIGNUP=true` for automatic personal workspaces. The blueprint defaults to invitation-only access. Change that value in the blueprint when managing the setting through Blueprint sync.
* Personal workspaces supply their [provider keys in Integrations](provider-keys.md). You can leave `GROQ_API_KEY` and `HINDSIGHT_API_KEY` unset. For pre-provisioned teams, optional defaults apply independently until a workspace manages each service. Removing a saved key will not restore a server key. For existing remote memories, retain access to the original Hindsight project.
* For optional issue publishing, manually add `GITHUB_TOKEN`, `GITHUB_REPOSITORY` and `GITHUB_ORGANIZATION_ID` to the backend. Keep existing settings when upgrading. Never send the migration password or the local CLI adapter to Render.
* Free instances may sleep. On a single-instance restart, the first workspace run lookup marks interrupted jobs failed so the operator can retry. Confirm the proxy hop count described in [access and data handling](security.md). See [Render FastAPI](https://render.com/docs/deploy-fastapi) and [free service limits](https://render.com/docs/free).

## Vercel frontend

Use apps/web as root, Vite, npm ci, npm run build and dist. Set VITE_API_URL to the Render HTTPS origin without a trailing slash. The checked-in rewrite supports deep links. See [Vercel Vite guidance](https://vercel.com/docs/frameworks/frontend/vite). Update Supabase redirects and backend CORS.

## Release handoff

- Build the tested commit from the team's chosen branch. Confirm both workflows, the Docker Compose smoke check and the release diff.
- Rotate demo provider keys before release. Use a separate private workspace and an issue credential restricted to the approved repository. Verify the organization mapping.
- Confirm the frontend knows only VITE_API_URL. Check the exact allowed origin, OAuth callback, frontend return URL, membership UUID and database role against the destination environment.
- Keep one API process. Confirm the trusted proxy hop configuration and which address is rate limited using two independent clients. Check backup and restore procedures with the database operator.
- Open `/demo` signed out. Confirm the saved comparison needs no API calls. Sign in with a fresh account and save temporary workspace credentials. Rehearse a synthetic report, memory off and on, a reviewed draft and sign-out. Publish only in an authorized sandbox. A second new account should see neither the first account's data nor its key status. With signup disabled, an account without membership must get 403.

## Verification and rollback

Check /health and /api/v1/config, sign in, verify membership, navigate to a nested route, test memory, then sign out. Do not expose local mode publicly.

For a frontend rollback, keep the current API if compatible. For an API rollback, stop traffic and workers first. Preserve the upgraded ledger, migration history and audit records. An earlier API can send staged notes during analysis, comparison or verification without an admin choosing **Sync pending**. The deletion flag cannot prevent that transfer.

An older build that ignores workspace keys could charge the wrong account or send history to the wrong destination. Require workspace key support on rollback. Only start a replacement API that enforces the [delivery rules](memory-architecture.md#sync-and-deletion) and passes the [rollback checks](testing.md#api-rollback-checks). If no compatible build is available, keep the API offline until the fix is backported or a corrected build is ready. Never run old and new workers together.
