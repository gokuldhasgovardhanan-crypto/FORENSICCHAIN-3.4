insert into storage.buckets(id,name,public,file_size_limit,allowed_mime_types)
values('fc22-evidence','fc22-evidence',false,52428800,array['application/octet-stream'])
on conflict(id) do nothing;
do $$ begin
 if not exists(select 1 from storage.buckets where id='fc22-evidence' and public is false)
 then raise exception 'Private bucket required';end if;
end $$;
