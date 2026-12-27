create table if not exists fc2.processing(
 blob_id uuid primary key references fc2.blobs(id),
 state text not null default 'queued' check(state in ('queued','running','verified','failed')),
 attempts int not null default 0,available_at timestamptz not null default now(),
 lease uuid, details jsonb, error_code text,checked_at timestamptz,
 archive_state text not null default 'waiting' check(archive_state in ('waiting','uploading','verified','failed')),
 archive_attempts int not null default 0,archive_at timestamptz not null default now(),
 archive_lease uuid,archived_at timestamptz,archive_sha256 text,archive_error text
);
alter table fc2.processing enable row level security;
revoke all on fc2.processing from public;
grant select,insert,update on fc2.processing to fc2_runtime;
drop policy if exists fc2_api on fc2.processing;
create policy fc2_api on fc2.processing to fc2_runtime using (true) with check (true);
create index if not exists fc2_pending_intake on fc2.processing(state,available_at);
create index if not exists fc2_pending_archive on fc2.processing(archive_state,archive_at);
create or replace function fc2.queue_blob() returns trigger language plpgsql security invoker set search_path='' as $body$
begin
 insert into fc2.processing(blob_id) values(new.id) on conflict do nothing;
 return new;
end $body$;
revoke all on function fc2.queue_blob() from public;
drop trigger if exists intake_queue on fc2.blobs;
create trigger intake_queue after insert on fc2.blobs for each row execute function fc2.queue_blob();
insert into fc2.processing(blob_id) select id from fc2.blobs on conflict do nothing;
