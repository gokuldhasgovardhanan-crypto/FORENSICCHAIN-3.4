-- Run as the trusted DB owner after creating a separate LOGIN role named fc2_runtime.
-- Never expose fc2 in Supabase Data API. The API authenticates users and checks case scope.
begin;
grant usage on schema fc2 to fc2_runtime;
grant select,insert on all tables in schema fc2 to fc2_runtime;
grant update on fc2.users,fc2.login_budget,fc2.cases,fc2.memberships,fc2.seals,fc2.locations,fc2.transfers,fc2.inspections,fc2.exceptions,fc2.jobs,fc2.outbox,fc2.notifications to fc2_runtime;
grant update(custodian,location_id) on fc2.evidence to fc2_runtime;
grant delete on fc2.sessions,fc2.login_budget to fc2_runtime;
do $$
declare t text;
begin
 for t in select tablename from pg_catalog.pg_tables where schemaname='fc2' loop
   execute format('drop policy if exists fc2_api on fc2.%I',t);
   execute format('create policy fc2_api on fc2.%I to fc2_runtime using (true) with check (true)',t);
 end loop;
end $$;
commit;
