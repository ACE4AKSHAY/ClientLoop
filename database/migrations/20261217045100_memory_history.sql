set local search_path to clientloop, pg_catalog;

-- Extracted commitments use the source report's time. Manual entries have their own clock.
alter table client_promises add column entered_at timestamptz;
update client_promises p set entered_at=a.created_at
from audit_logs a where a.organization_id=p.organization_id and a.entity_type='promise'
and a.entity_id=p.id and a.action='created';
update memories m set occurred_at=p.entered_at from client_promises p
where m.organization_id=p.organization_id and m.source_id=p.id and m.category='promise'
and p.entered_at is not null and m.occurred_at < p.entered_at;

-- A timed-out request may have reached Hindsight. Preserve this flag across local edits.
alter table memories add column may_be_remote boolean not null default false;
update memories set may_be_remote=true where status in ('retained','failed');
