begin;
create schema if not exists fc2;
revoke all on schema fc2 from public;
set local search_path=fc2,pg_catalog;
create table if not exists users (
  id uuid primary key, email text not null unique check(email=lower(email)), name text not null,
  role text not null check(role in ('administrator','officer','investigator','custodian','expert','supervisor','judicial')),
  password_hash text not null, active boolean not null default true,
  failed_attempts integer not null default 0, locked_until timestamptz,
  created_at timestamptz not null default now()
);
create table if not exists sessions (
 token_hash text primary key, user_id uuid not null references users(id), expires_at timestamptz not null
);
create index if not exists fc2_sessions_user on sessions(user_id);
create table if not exists login_budget (
 bucket text primary key, attempts int not null, expires_at timestamptz not null
);
create table if not exists cases (
 id uuid primary key, reference text not null unique, title text not null, category text not null, description text not null,
 incident_at timestamptz not null, location text not null, department text not null,
 priority text not null check(priority in ('normal','high','urgent')),
 status text not null default 'open' check(status in ('open','closed','archived')),
 created_by uuid not null references users(id), created_at timestamptz not null default now()
);
create table if not exists memberships (
 case_id uuid not null references cases(id), user_id uuid not null references users(id),
 restricted boolean not null default false, primary key(case_id,user_id)
);
create index if not exists fc2_members_by_user on memberships(user_id,case_id);
create table if not exists locations (
 id uuid primary key, code text not null unique, room text not null, section text not null,
 shelf text not null, compartment text not null, capacity int not null check(capacity>0),
 custodian uuid not null references users(id)
);
create table if not exists blobs (
 id uuid primary key, case_id uuid not null references cases(id), filename text not null,
 content_type text not null, sha256 text not null check(sha256 ~ '^[0-9a-f]{64}$'),
 size_bytes int not null check(size_bytes>0), nonce bytea not null check(octet_length(nonce)=12),
 ciphertext bytea not null, created_at timestamptz not null default now()
);
create table if not exists evidence (
 id uuid primary key, reference text not null unique, case_id uuid not null references cases(id), 
 kind text not null check(kind in ('digital','physical')), title text not null, category text not null,
 description text not null default '', sensitivity text not null check(sensitivity in ('standard','restricted')),
 registered_by uuid not null references users(id), registered_at timestamptz not null default now(),
 original_id uuid references blobs(id), reference_sha256 text check(reference_sha256 is null or reference_sha256 ~ '^[0-9a-f]{64}$'),
 custodian uuid not null references users(id), location_id uuid references locations(id),
 check((kind='digital')=(original_id is not null))
);
create index if not exists fc2_ev_by_case on evidence(case_id,registered_at desc);
create index if not exists fc2_ev_by_location on evidence(location_id) where location_id is not null;
create table if not exists seals (
 id uuid primary key, evidence_id uuid not null references evidence(id),
 serial text not null unique, reference_photo uuid not null references blobs(id),
 applied_by uuid not null references users(id), applied_at timestamptz not null default now(),
 previous_id uuid references seals(id), replacement_reason text, authorising_user uuid references users(id),
 replaced_at timestamptz
);
create unique index if not exists fc2_one_active_seal on seals(evidence_id) where replaced_at is null;
create table if not exists object_views (
 evidence_id uuid not null references evidence(id), blob_id uuid not null references blobs(id),
 view_label text not null, submitted_by uuid not null references users(id), created_at timestamptz not null default now(),
 primary key(evidence_id,view_label)
);
create table if not exists events (
 event_id uuid primary key, evidence_id uuid not null references evidence(id), seq integer not null,
 event_type text not null, actor uuid not null references users(id), happened_at timestamptz not null,
 device_at timestamptz, data jsonb not null, prev_hash text not null, event_hash text not null,
 unique(evidence_id,seq)
);
create table if not exists transfers (
 id uuid primary key, evidence_id uuid not null references evidence(id),
 sender uuid not null references users(id), recipient uuid not null references users(id),
 purpose text not null, requested_at timestamptz not null default now(),
 state text not null check(state in ('requested','pending_ledger','committed','locally_confirmed','rejected')),
 decision_at timestamptz, accept_event uuid references events(event_id), blockchain_tx text
);
create unique index if not exists fc2_single_transfer on transfers(evidence_id) where state in ('requested','pending_ledger');
create table if not exists inspections (
 id uuid primary key, evidence_id uuid not null references evidence(id), active_seal uuid references seals(id),
 seal_photo uuid references blobs(id), object_photo uuid references blobs(id), object_view text not null,
 manual_serial text, user_note text not null, submitted_by uuid not null references users(id),
 status text not null default 'queued' check(status in ('queued','completed','failed')),
 result jsonb, created_at timestamptz not null default now(), completed_at timestamptz
);
create index if not exists fc2_inspections_evidence on inspections(evidence_id,created_at desc);
create table if not exists exceptions (
 id uuid primary key, evidence_id uuid not null references evidence(id),
 inspection_id uuid references inspections(id), severity text not null check(severity in ('review','high','critical')),
 reasons jsonb not null, status text not null default 'open' check(status in ('open','resolved','upheld')),
 opened_at timestamptz not null default now(), unique(inspection_id)
);
create index if not exists fc2_open_exceptions on exceptions(evidence_id) where status in ('open','upheld');
create table if not exists reviews (
 id uuid primary key, exception_id uuid not null unique references exceptions(id),
 reviewer uuid not null references users(id), decision text not null, reason text not null, created_at timestamptz not null default now()
);
create table if not exists jobs (
 id uuid primary key, inspection_id uuid not null unique references inspections(id),
 state text not null default 'queued' check(state in ('queued','running','succeeded','failed')),
 attempts int not null default 0, available_at timestamptz not null default now(),
 locked_until timestamptz, lease uuid, last_error text
);
create index if not exists fc2_jobs_due on jobs(available_at) where state in ('queued','running');
create table if not exists outbox (
 event_id uuid primary key references events(event_id), evidence_id uuid not null references evidence(id),
 state text not null check(state in ('not_configured','queued','running','committed','retry','failed')),
 digest text not null, tx_id text, ledger_time timestamptz, tries int not null default 0,
 next_attempt timestamptz not null default now(), lease uuid, last_error text
);
create index if not exists fc2_outbox_due on outbox(next_attempt) where state in ('queued','retry','running');
create table if not exists notifications (
 id uuid primary key, case_id uuid not null references cases(id), evidence_id uuid references evidence(id),
 user_id uuid not null references users(id), kind text not null, created_at timestamptz not null default now(), read_at timestamptz
);
create index if not exists fc2_notifications_user on notifications(user_id,created_at desc);
create table if not exists activity (
 id uuid primary key, case_id uuid references cases(id), actor uuid references users(id),
 action text not null, metadata jsonb not null, created_at timestamptz not null default now()
);
create index if not exists fc2_activity_case on activity(case_id,created_at desc);
create table if not exists packaging (
 id uuid primary key, case_id uuid not null references cases(id), category text not null,
 container text not null, handling text not null, storage text not null, guideline_ref text not null,
 approved_by uuid not null references users(id), created_at timestamptz not null default now()
);
create table if not exists models (
 id uuid primary key, model_key text not null, version text not null, sha256 text not null,
 metrics jsonb not null, status text not null default 'registered',
 reviewed_by uuid not null references users(id), created_at timestamptz not null default now(), unique(model_key,version)
);
create or replace function fc2.reject_mutation() returns trigger
language plpgsql set search_path = pg_catalog as $$
begin raise exception 'immutable record' using errcode='23000'; end; $$;
create or replace function fc2.reject_original_change() returns trigger
language plpgsql set search_path = pg_catalog as $$
begin
 if (to_jsonb(old)-array['custodian','location_id']) is distinct from (to_jsonb(new)-array['custodian','location_id']) then
  raise exception 'immutable evidence registration' using errcode='23000';
 end if;
 return new;
end; $$;
do $$
declare t text;
begin
 foreach t in array array['blobs','events','reviews','activity','object_views','packaging','models'] loop
   execute format('drop trigger if exists immutable on fc2.%I',t);
   execute format('create trigger immutable before update or delete on fc2.%I for each row execute function fc2.reject_mutation()',t);
 end loop;
 foreach t in array array['evidence','transfers','seals','cases','exceptions','inspections'] loop
   execute format('drop trigger if exists preserve on fc2.%I',t);
   execute format('create trigger preserve before delete on fc2.%I for each row execute function fc2.reject_mutation()',t);
 end loop;
 for t in select tablename from pg_catalog.pg_tables where schemaname='fc2' loop
   execute format('alter table fc2.%I enable row level security',t);
 end loop;
end; $$;
drop trigger if exists evidence_registration_guard on evidence;
create trigger evidence_registration_guard before update on evidence for each row execute function fc2.reject_original_change();
commit;
