-- Bind any reconciliation to one reviewed attempt and its GitHub account.
alter table clientloop.tickets
  add column publication_id uuid,
  add column publication_author bigint,
  add column publication_started_at timestamptz;
