-- A short-lived encrypted PKCE verifier per linked user. Never exposed to the Data API.
create table if not exists fc2.password_recovery (
  user_id uuid primary key references fc2.users(id) on delete cascade,
  sealed bytea not null,
  expires_at timestamptz not null
);
alter table fc2.password_recovery enable row level security;
revoke all on fc2.password_recovery from public;
grant select,insert,update,delete on fc2.password_recovery to fc2_runtime;
drop policy if exists fc2_recovery_backend on fc2.password_recovery;
create policy fc2_recovery_backend on fc2.password_recovery to fc2_runtime using (true) with check (true);
