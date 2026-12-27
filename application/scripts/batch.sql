do $batch$
declare
  src jsonb; i int; n int; k text; ref text; cr text; kind text; title text;
  cid uuid; eid uuid; bid uuid; ev uuid; tid uuid; owner_id uuid; recv uuid;
  officer uuid:='3dac0ded-6501-4445-a1f7-4e9e42ef89aa';
  keeper uuid:='ff170006-2d31-41b3-aba5-2f169a38ad42';
  expert uuid:='2fe84738-afb9-45fd-affa-ceebbfd492cb';
  h text; bytes bytea; stamp timestamptz; t timestamptz; state_name text;
  prev text; dig text; act text; actor_id uuid; payload text; wire text; seqno int;
  theme text; room uuid; decision uuid;
begin
 perform set_config('TimeZone','UTC',true);
 if (select count(*) from fc2.users where id in (officer,keeper,expert) and not active and email like 'syn26-%@example.invalid')<>3 then raise exception 'Missing SYN26 fixtures';end if;
 for src in select value from jsonb_array_elements('__PAYLOAD__'::jsonb) loop
  i:=(src->>0)::int;k:=src->>1;h:=src->>2;bytes:=decode(src->>3,'base64');
  n:=4+(i-1)%97; cr:='SYN22-C'||lpad(n::text,3,'0');cid:=md5(cr)::uuid;
  ref:='SYN22-'||k||lpad(i::text,4,'0');eid:=md5(ref)::uuid;bid:=md5(ref||'-file')::uuid;tid:=md5(ref||'-move')::uuid;
  if exists(select 1 from fc2.evidence where id=eid and reference=ref and case_id=cid) then continue;end if;
  theme:=(array['Parcel discrepancy','Archive inventory','Lost property','Office access review','Store inventory','Transit property','Exhibit reconciliation'])[1+n%7];
  stamp:='2026-07-01 09:00:00+00'::timestamptz+n*interval '1 day';
  if not exists(select 1 from fc2.cases where id=cid and reference=cr and created_by=officer) then
   insert into fc2.cases values(cid,cr,'[SYN22] '||theme||' '||n,theme,'Fictional software test only',stamp,'Training site '||n,'Research unit',(array['normal','normal','high','urgent'])[1+n%4],'open',officer,stamp+interval '5 min');
   insert into fc2.memberships values(cid,officer,false),(cid,keeper,false),(cid,expert,false);
  end if;
  stamp:=stamp+interval '15 minutes'+i*interval '1 minute';
  kind:=case when k='D' then 'digital' else 'physical' end;
  title:=case when k='D' then 'Inventory note' else (array['Key ring','Watch','Bag','Badge','Phone','Wallet','Notebook'])[1+i%7] end;
  recv:=case when k='D' then expert else keeper end;
  state_name:=case (i+case when k='D' then 1 else 0 end)%10 when 0 then 'requested' when 1 then 'rejected' else 'locally_confirmed' end;
  owner_id:=case when state_name='locally_confirmed' then recv else officer end;
  room:=null;
  if k='P' then
   room:=md5(ref||'-bin')::uuid;
   insert into fc2.locations values(room,ref||'-BIN','Training room','SYN22',n::text,i::text,1,owner_id);
  end if;
  insert into fc2.blobs values(bid,cid,ref||case when k='D' then '.txt' else '.png' end,case when k='D' then 'text/plain' else 'image' end,h,octet_length(bytes)-28,substring(bytes from 1 for 12),substring(bytes from 13),stamp);
  insert into fc2.evidence values(eid,ref,cid,kind,'[SYN22] '||title||' '||i,case when k='D' then 'document' else 'other' end,'Fictional training fixture','standard',officer,stamp,case when k='D' then bid end,case when k='D' then h end,owner_id,room);
  if k='P' then
   insert into fc2.seals(id,evidence_id,serial,reference_photo,applied_by,applied_at) values(md5(ref||'-seal')::uuid,eid,'T'||lpad(i::text,4,'0'),bid,officer,stamp);
  end if;
  prev:=repeat('0',64);decision:=null;
  for seqno in 1..(case when state_name='requested' then 2 else 3 end) loop
   ev:=md5(ref||'-event-'||seqno)::uuid;t:=stamp+(seqno-1)*interval '10 min';
   actor_id:=case when seqno=3 then recv else officer end;
   if seqno=1 then
    act:='EVIDENCE_REGISTERED';payload:=format('{"reference":"%s","sha256":"%s","synthetic":true}',ref,h);
   elsif seqno=2 then
    act:='TRANSFER_REQUESTED';payload:=format('{"recipient":"%s","synthetic":true,"transfer_id":"%s"}',recv,tid);
   else
    decision:=ev;act:=case when state_name='rejected' then 'TRANSFER_REJECTED' else 'TRANSFER_CONFIRMED_LOCAL_ONLY' end;
    payload:=format('{"sender":"%s","synthetic":true,"transfer_id":"%s"}',officer,tid);
   end if;
   wire:=format('["%s","%s",%s,"%s","%s","%s",null,%s,"%s"]',ev,eid,seqno,act,actor_id,to_char(t,'YYYY-MM-DD HH24:MI:SS')||'+00:00',payload,prev);
   dig:=encode(sha256(convert_to(wire,'UTF8')),'hex');
   insert into fc2.events values(ev,eid,seqno,act,actor_id,t,null,payload::jsonb,prev,dig);
   insert into fc2.outbox(event_id,evidence_id,state,digest) values(ev,eid,'not_configured',dig);
   prev:=dig;
  end loop;
  insert into fc2.transfers values(tid,eid,officer,recv,'SYN22 simulated training handoff',stamp+interval '10 min',state_name,case when decision is not null then t end,decision,null);
 end loop;
end $batch$;
