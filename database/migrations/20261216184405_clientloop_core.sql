-- Private schema. Only the API's non-owner role may use these grants.
create schema if not exists clientloop;
set local search_path to clientloop, pg_catalog;
do $$
begin
  if not exists(select 1 from pg_roles where rolname='clientloop_app') then
    create role clientloop_app login noinherit;
  end if;
end $$;
grant usage on schema clientloop to clientloop_app;
create table organizations(
 id uuid primary key default gen_random_uuid(), name text not null, created_at timestamptz default now(),
 shared_bank_id text not null unique default ('shared-'||gen_random_uuid()), settings jsonb not null default '{}'
);
create table users(
 id uuid primary key default gen_random_uuid(), organization_id uuid not null references organizations,
 auth_user_id uuid not null unique, name text not null, email text not null, role text not null check(role in ('admin','member')),
 unique(organization_id,id)
);
create table clients(
 id uuid primary key default gen_random_uuid(), organization_id uuid not null references organizations,
 name text not null, industry text not null, status text not null default 'active', created_at timestamptz default now(),
 memory_bank_id text unique not null default ('cl-'||gen_random_uuid()), preferences text not null default '',
 unique(organization_id,name), unique(organization_id,id)
);
create table client_contacts(
 id uuid primary key default gen_random_uuid(), organization_id uuid not null, client_id uuid not null,
 name text not null, email text not null, role text, is_verified boolean not null default false,
 foreign key(organization_id,client_id) references clients(organization_id,id),
 unique(organization_id,client_id,id),unique(organization_id,client_id,email)
);
create table projects(
 id uuid primary key default gen_random_uuid(), organization_id uuid not null, client_id uuid not null,
 name text not null, repository_url text, status text not null default 'active',
 foreign key(organization_id,client_id) references clients(organization_id,id),
 unique(organization_id,client_id,id), unique(organization_id,id), unique(organization_id,client_id,name)
);
create table developers(
 id uuid primary key default gen_random_uuid(), organization_id uuid not null references organizations, name text not null,
 github_username text, skills text[] not null, active_status boolean not null default true, available boolean not null default true,
 workload integer not null default 0 check(workload>=0), unique(organization_id,id),unique(organization_id,github_username)
);
create table developer_projects(
 organization_id uuid not null, project_id uuid not null, developer_id uuid not null, repo_owner boolean not null default false,
 primary key(organization_id,project_id,developer_id),
 foreign key(organization_id,project_id) references projects(organization_id,id),
 foreign key(organization_id,developer_id) references developers(organization_id,id)
);
create table feedback(
 id uuid primary key default gen_random_uuid(), organization_id uuid not null, client_id uuid not null, project_id uuid not null,
 contact_id uuid, source text not null, original_content text not null, external_reference text, attachments text[] default '{}',
 submitted_at timestamptz not null default now(), submitted_by uuid not null, processing_status text not null default 'new',
 foreign key(organization_id,client_id,project_id) references projects(organization_id,client_id,id),
 foreign key(organization_id,client_id,contact_id) references client_contacts(organization_id,client_id,id),
 foreign key(organization_id,submitted_by) references users(organization_id,id),
 unique(organization_id,id), unique(organization_id,client_id,project_id,id)
);
create index feedback_time on feedback(organization_id,client_id,project_id,submitted_at desc);
create table agent_runs(
 id uuid primary key default gen_random_uuid(), organization_id uuid not null, feedback_id uuid not null, memory_mode boolean not null,
 experiment boolean not null default false, execution_status text not null default 'queued', started_at timestamptz default now(),
 completed_at timestamptz, error_details text, result jsonb, events jsonb not null default '[]', actor_id uuid not null,
 foreign key(organization_id,feedback_id) references feedback(organization_id,id),
 foreign key(organization_id,actor_id) references users(organization_id,id), unique(organization_id,id)
);
create unique index one_running on agent_runs(organization_id,feedback_id) where execution_status in ('running','queued');
create index runs_time on agent_runs(organization_id,started_at desc);
create table extracted_issues(
 id uuid primary key default gen_random_uuid(), organization_id uuid not null, feedback_id uuid not null, run_id uuid,
 category text not null, feature text not null, summary text not null, severity text not null, urgency text not null,
 confidence real check(confidence between 0 and 1), structured_data jsonb not null,
 foreign key(organization_id,feedback_id) references feedback(organization_id,id),
 foreign key(organization_id,run_id) references agent_runs(organization_id,id), unique(organization_id,feedback_id,id)
);
create table tickets(
 id uuid primary key default gen_random_uuid(), organization_id uuid not null, feedback_id uuid not null, issue_id uuid not null,
 title text not null, body text not null, priority text not null, status text not null default 'draft', created_at timestamptz not null default now(),
 repository text, github_issue_number integer, github_issue_url text, github_id bigint unique, github_assignees text[],
 approved_by uuid, sync_status text, last_error text, reviewed boolean not null default false, dedup_key text not null,
 foreign key(organization_id,feedback_id,issue_id) references extracted_issues(organization_id,feedback_id,id),
 foreign key(organization_id,approved_by) references users(organization_id,id), unique(organization_id,id), unique(organization_id,dedup_key),
 unique(repository,github_issue_number)
);
create index ticket_feedback on tickets(organization_id,feedback_id);
create table assignments(
 id uuid primary key default gen_random_uuid(), organization_id uuid not null, ticket_id uuid not null, developer_id uuid not null,
 assignment_reason text not null, recommendation_confidence real, approved_by uuid,
 foreign key(organization_id,ticket_id) references tickets(organization_id,id),
 foreign key(organization_id,developer_id) references developers(organization_id,id),
 foreign key(organization_id,approved_by) references users(organization_id,id), unique(organization_id,ticket_id,developer_id)
);
create table ticket_sync(
 id uuid primary key default gen_random_uuid(), organization_id uuid not null, ticket_id uuid not null, state text not null,
 created_at timestamptz default now(),foreign key(organization_id,ticket_id) references tickets(organization_id,id)
);
create table resolutions(
 id uuid primary key default gen_random_uuid(), organization_id uuid not null, ticket_id uuid not null, developer_id uuid not null,
 root_cause text not null, technical_explanation text not null, resolution_description text not null, changed_components text[] not null,
 testing_evidence text not null, verified boolean not null default false, verification_source text, verified_by uuid, verified_at timestamptz,
 client_confirmed boolean not null default false, recurrence_info text, resolved_at timestamptz not null default now(),
 foreign key(organization_id,ticket_id) references tickets(organization_id,id),
 foreign key(organization_id,developer_id) references developers(organization_id,id),
 foreign key(organization_id,verified_by) references users(organization_id,id),
 check(not verified or (verification_source is not null and verified_by is not null and verified_at is not null)),
 check(not client_confirmed or verified), unique(organization_id,id)
);
create index fix_ticket on resolutions(organization_id,ticket_id);
create table client_promises(
 id uuid primary key default gen_random_uuid(),organization_id uuid not null,client_id uuid not null,project_id uuid not null,
 description text not null,responsible_user_id uuid,deadline date,status text not null default 'pending',source_feedback_id uuid not null,
 ticket_id uuid, foreign key(organization_id,client_id,project_id,source_feedback_id) references feedback(organization_id,client_id,project_id,id),
 foreign key(organization_id,responsible_user_id) references users(organization_id,id),
 foreign key(organization_id,ticket_id) references tickets(organization_id,id),unique(organization_id,source_feedback_id,description)
);
create table memory_settings(
 organization_id uuid not null,client_id uuid not null,enabled boolean not null default true,
 retention_days integer not null default 365 check(retention_days between 1 and 3650),
 primary key(organization_id,client_id), foreign key(organization_id,client_id) references clients(organization_id,id)
);
create table memories(
 id uuid primary key default gen_random_uuid(), organization_id uuid not null, client_id uuid not null, project_id uuid not null,
 feedback_id uuid not null,source_id uuid not null,category text not null,content text not null, metadata jsonb not null default '{}',
 occurred_at timestamptz not null default now(), created_at timestamptz not null default now(), status text not null default 'pending',
 last_error text, unique(organization_id,category,source_id),
 foreign key(organization_id,client_id,project_id,feedback_id) references feedback(organization_id,client_id,project_id,id)
);
create index memory_scope on memories(organization_id,client_id,project_id,occurred_at desc);
create table audit_logs(
 id uuid primary key default gen_random_uuid(), organization_id uuid not null,actor_id uuid not null,action text not null,
 entity_type text not null,entity_id uuid not null,created_at timestamptz default now(),
 foreign key(organization_id,actor_id) references users(organization_id,id)
);
create index audit_time on audit_logs(organization_id,created_at desc);
-- Supabase Auth subjects map to one workspace per membership in v1.
alter table users enable row level security;
create policy self_read on users for select to clientloop_app
 using (auth_user_id=nullif(current_setting('clientloop.subject',true),'')::uuid);
grant select on users to clientloop_app;
alter table organizations enable row level security;
create policy own_org on organizations to clientloop_app
 using (id=nullif(current_setting('clientloop.org',true),'')::uuid)
 with check (id=nullif(current_setting('clientloop.org',true),'')::uuid);
grant select,update(name,settings) on organizations to clientloop_app;
do $$
declare tbl text;
begin
 foreach tbl in array array['clients','client_contacts','projects','developers','developer_projects','feedback',
 'agent_runs','extracted_issues','tickets','assignments','ticket_sync','resolutions','client_promises','memory_settings','memories','audit_logs']
 loop
 execute format('alter table %I enable row level security',tbl);
 execute format('create policy workspace on %I to clientloop_app using (organization_id=nullif(current_setting(''clientloop.org'',true),'''')::uuid) with check (organization_id=nullif(current_setting(''clientloop.org'',true),'''')::uuid)',tbl);
 execute format('grant select,insert,update on %I to clientloop_app',tbl);
 end loop;
end $$;
grant delete on memories to clientloop_app;
revoke update on audit_logs,feedback,ticket_sync from clientloop_app;
grant update(processing_status) on feedback to clientloop_app;
