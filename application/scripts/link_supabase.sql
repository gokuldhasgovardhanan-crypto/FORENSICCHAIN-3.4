-- Run as the project owner in the Supabase SQL Editor after creating
-- and confirming a user. Substitute that user's UUID below.
do $link$
declare
  target uuid := 'REPLACE_WITH_CONFIRMED_USER_UUID';
  assigned_role text := 'officer';
  display_name text := 'Training officer';
  account text;
begin
  select lower(email) into strict account from auth.users
    where id=target and email_confirmed_at is not null and deleted_at is null
      and not coalesce(is_anonymous,false) and email is not null;
  insert into fc2.users(id,email,name,role,password_hash)
    values(target,account,display_name,assigned_role,'!supabase!');
  insert into fc2.memberships(case_id,user_id,restricted)
    select id,target,false from fc2.cases
    where reference in ('SYN26-C01','SYN26-C02','SYN26-C03')
       or (created_by='3dac0ded-6501-4445-a1f7-4e9e42ef89aa' and reference ~ '^SYN22-C[0-9]{3}$' and id=md5(reference)::uuid);
  insert into fc2.activity(id,actor,action,metadata)
    values(gen_random_uuid(),target,'AUTH_LINK_PROVISIONED',jsonb_build_object('role',assigned_role,'provisioned_by',current_user));
end $link$;
