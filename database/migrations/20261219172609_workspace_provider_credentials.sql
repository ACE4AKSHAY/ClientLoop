set local search_path to clientloop, pg_catalog;

-- No raw credential column. A cleared slot stays workspace-managed so removing
-- a key cannot silently switch future requests to the operator's account.
create table provider_credentials (
  organization_id uuid not null references organizations(id) on delete cascade,
  slot text not null check (slot in ('ai', 'memory')),
  provider text not null,
  ciphertext bytea,
  primary key (organization_id, slot),
  check ((slot='ai' and provider in ('groq','openai','openrouter'))
      or (slot='memory' and provider='hindsight'))
);
revoke all on provider_credentials from public;
alter table provider_credentials enable row level security;
grant select,insert,update(provider,ciphertext) on provider_credentials to clientloop_app;
create policy scoped_read on provider_credentials for select to clientloop_app
  using (organization_id=nullif(current_setting('clientloop.org',true),'')::uuid
    and exists (select 1 from users u where u.organization_id=provider_credentials.organization_id
      and u.auth_user_id=nullif(current_setting('clientloop.subject',true),'')::uuid));
create policy admin_write on provider_credentials for all to clientloop_app
  using (organization_id=nullif(current_setting('clientloop.org',true),'')::uuid
    and exists (select 1 from users u where u.organization_id=provider_credentials.organization_id
      and u.auth_user_id=nullif(current_setting('clientloop.subject',true),'')::uuid
      and u.role='admin'));
