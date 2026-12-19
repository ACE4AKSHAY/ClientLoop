# Hosting ClientLoop for judges

Use the web app and API from the same revision. The judge API accepts only invited members of the dedicated synthetic Cedar workspace. Each judge uses their own GitHub login. The hosting operator controls both provider keys. A GitHub repository URL alone cannot run an agent.

## 1. Check the database

Use the existing project if the team already prepared it. In Supabase SQL Editor run this read-only check.

```sql
select o.id as judge_organization_id,
       (select f.id from clientloop.feedback f where f.organization_id=o.id
        order by f.submitted_at desc limit 1) as latest_report,
       (select count(*) from clientloop.memories m where m.organization_id=o.id
        and m.status='retained') as retained,
       (select count(*) from clientloop.audit_logs a where a.organization_id=o.id
        and a.action='judge action') as actions_used
from clientloop.organizations o where o.settings->>'fixture'='cedar-judge-v1';
```

The prepared workspace contains six fictional reports, two simulated verified fixes, and eight retained documents after its first comparison. Use its existing Hindsight project. Switching projects leaves the stored document references pointing to the original bank. Skip initialization when these records are present.

## 2. Configure a dedicated API

Follow [deployment](deployment.md) for the restricted TLS database connection, GitHub OAuth, exact allowed origin, Supabase callback and proxy settings. Store these values in the backend host's private environment. Replace all placeholders.

```dotenv
APP_MODE=supabase
GITHUB_WORKSPACE_SIGNUP=false
DATABASE_URL=<restricted clientloop_app connection>
SUPABASE_URL=<project URL>
SUPABASE_PUBLISHABLE_KEY=<project publishable key>
ALLOWED_ORIGIN=<exact HTTPS frontend origin>
MEMORY_PROVIDER=hindsight
HINDSIGHT_URL=https://api.hindsight.ai
HINDSIGHT_API_KEY=<private key for the prepared project>
GROQ_API_KEY=<private key>
GROQ_MODEL=openai/gpt-oss-120b
JUDGE_ORGANIZATION_ID=<judge_organization_id from step 1>
JUDGE_ACCESS_UNTIL=<end of judging in ISO 8601 with offset>
JUDGE_ACTION_LIMIT=20
```

Use a timestamp like `YYYY-MM-DDTHH:MM:SS+05:30` with real digits. Set both the organization and deadline when enabling judging. The three judge settings are optional as a group for a regular server. Leave local credentials, database owner credentials, GitHub write tokens and CLI access out of the API environment. Use one API worker. Set only `VITE_API_URL` to the API origin in the frontend.

## 3. Invite each judge privately

Ask the judge to use **Continue with GitHub** once. A first visit may show a membership error. Confirm their account with them and locate the Auth UUID in the Supabase dashboard. As the database operator, replace the two placeholders below. Run once per approved judge.

```sql
insert into clientloop.users (organization_id,auth_user_id,name,email,role)
select o.id, u.id, 'Judge', u.email, 'member'
from auth.users u cross join clientloop.organizations o
where o.id='<judge_organization_id>'::uuid and o.settings->>'fixture'='cedar-judge-v1'
  and u.id='<verified_auth_uuid>'::uuid and u.email_confirmed_at is not null
  and exists (select 1 from auth.identities i where i.user_id=u.id and i.provider='github')
on conflict (auth_user_id) do nothing
returning organization_id,role;
```

One returned row confirms the invitation. If there is no row, check the verified account and existing membership. Each account belongs to one workspace. Preserve existing team memberships. The fictional author has no Auth account. Never give a judge dashboard access or a shared password.

## 4. Rehearse and close

1. Confirm `/health` returns OK. An unsigned request to `/api/v1/workspace` must return 401. A signed-in account with no invitation must receive 403.
2. Have an invited reviewer reload `/compare/<latest_report>`. Open the saved comparison, then **Run comparison**. Check the sources behind the priority decision.
3. In **Memory explorer**, select **Cedar & Co** and **Merchant dashboard**. Leave both checkboxes off. Ask “Who fixed slow order totals and how?” and choose **Retrieve evidence**.
4. The existing UI also shows team controls. The API blocks edits, new feedback, approvals, publication, manual sync, reflection and shared searches during judging. Comparisons can retain the selected synthetic report and save an activity record. Each accepted comparison or recall uses one action across the workspace, including failures. Quota persists through restarts. One action can involve several provider calls. Set any spending caps separately with the providers.
5. At the limit, saved comparisons remain readable until expiry. At the deadline, new protected requests return 403, including existing sessions. Work already accepted may finish. Stop the dedicated service and revoke its temporary provider keys. Keep other versions of the API away from this database during judging.

## Initializing a different empty project

Only the operator needs these steps. Apply the [schema migrations](deployment.md) in order, then run [judging.sql](../database/seed/judging.sql) in SQL Editor. This dedicated, repeatable fixture creates private synthetic data with fresh identifiers. The standard local demo seed stays on local databases.

Before enabling the judge settings, configure the operator shell with the hosted API settings from step 2, excluding all `JUDGE_*` entries. Obtain the non-login fixture reference with the following read-only query.

```sql
select u.auth_user_id from clientloop.users u join clientloop.organizations o on o.id=u.organization_id
where o.settings->>'fixture'='cedar-judge-v1' and u.email='fixture@example.test' and u.role='admin'
and not exists (select 1 from auth.users a where a.id=u.auth_user_id);
```

Run `python scripts/prepare_judging.py` from the repository root and provide that fixture reference. This explicit step sends synthetic history to Hindsight and runs a Groq comparison. It uses the scoped database role and creates no GitHub issues. A repeat with a successful comparison already present skips provider calls. Check step 1 before opening access.
