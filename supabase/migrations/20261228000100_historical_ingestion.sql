begin;
alter table public.historical_tickets
 add source_status text check(source_status in ('resolved','unresolved','reopened')),
 add source_verified boolean not null default false,
 add constraint verified_resolution check(not source_verified or (resolved and source_status is not distinct from 'resolved'));
alter table public.historical_ticket_messages add sent_at timestamptz;

create table public.ingestion_runs (
 id uuid primary key default gen_random_uuid(),
 actor_id uuid not null references public.profiles,
 format text not null check(format in ('json','csv')),
 total integer not null check(total between 1 and 500),
 inserted integer not null default 0, updated integer not null default 0,
 skipped integer not null default 0, rejected integer not null default 0,
 created_at timestamptz not null default clock_timestamp(), completed_at timestamptz
);
create index ingestion_recent on public.ingestion_runs(created_at desc);
create table public.ingestion_errors (
 run_id uuid references public.ingestion_runs not null,
 position integer not null check(position between 1 and 500),
 reason text not null check(reason ~ '^(Invalid [a-z_]+|Duplicate ticket ID|Check fields, order and verification|Invalid content or ticket too large)$'),
 created_at timestamptz not null default now(),
 primary key(run_id,position)
);
alter table public.ingestion_runs enable row level security;
alter table public.ingestion_errors enable row level security;
revoke all on public.ingestion_runs,public.ingestion_errors from public,anon,authenticated;
grant select on public.ingestion_runs,public.ingestion_errors to authenticated;
create policy admin_runs on public.ingestion_runs for select to authenticated using (solvanta_private.my_role()='admin');
create policy admin_errors on public.ingestion_errors for select to authenticated using (solvanta_private.my_role()='admin');

create function public.ingestion_summary() returns jsonb language plpgsql stable security definer set search_path='' as $$
begin
 if solvanta_private.my_role() is distinct from 'admin' then raise insufficient_privilege; end if;
 return jsonb_build_object('runs',(select count(*) from public.ingestion_runs),
  'tickets',(select count(*) from public.historical_tickets),
  'messages',(select count(*) from public.historical_ticket_messages),
  'verified',(select count(*) from public.historical_tickets where source_verified));
end $$;

create function public.import_history(file_format text, records jsonb, issues jsonb)
returns jsonb language plpgsql security definer set search_path='' as $$
declare
 r public.ingestion_runs%rowtype;
 item jsonb;
 old_hash text;
 fingerprint text;
 ticket uuid;
 total_count integer;
begin
 if solvanta_private.my_role() is distinct from 'admin' then raise insufficient_privilege; end if;
 total_count := jsonb_array_length(records)+jsonb_array_length(issues);
 if total_count is null or total_count not between 1 and 500 or octet_length(records::text)>5000000 then
  raise exception 'Invalid batch' using errcode='22023';
 end if;
 -- Serialize imports so concurrent submissions cannot both insert the same case.
 lock table public.historical_tickets in share row exclusive mode;
 insert into public.ingestion_runs(actor_id,format,total,rejected)
 values(auth.uid(),file_format,total_count,jsonb_array_length(issues)) returning * into r;
 insert into public.ingestion_errors(run_id,position,reason)
 select r.id,e.position,e.reason from jsonb_to_recordset(issues) as e(position integer,reason text);
 for item in select value from jsonb_array_elements(records) loop
  if (item->>'source_ticket_id' ~ '^[A-Za-z0-9_-]{1,80}$'
      and jsonb_array_length(item->'messages') between 1 and 100
      and jsonb_typeof(item->'is_verified')='boolean'
      and length(trim(item->>'product'))>0
      and (not (item->>'is_verified')::boolean or
       (item->>'status'='resolved' and (item->>'verification_sequence')::int=jsonb_array_length(item->'messages')
         and item->'messages'->-1->>'speaker'='customer'))) is not true then
   raise exception 'Invalid record' using errcode='22023';
  end if;
  fingerprint := encode(sha256(convert_to(item::text,'UTF8')),'hex');
  select id,content_hash into ticket,old_hash from public.historical_tickets where source_id=item->>'source_ticket_id';
  if old_hash=fingerprint then
   r.skipped:=r.skipped+1;
   continue;
  elsif ticket is null then
   insert into public.historical_tickets(source_id,content_hash,resolved,source_status,source_verified,metadata,ingestion_status)
   values(item->>'source_ticket_id',fingerprint,item->>'status'='resolved',item->>'status',
     (item->>'is_verified')::boolean,item-'messages','imported') returning id into ticket;
   r.inserted:=r.inserted+1;
  else
   update public.knowledge_records set is_verified=false where source_ticket_id=ticket;
   delete from public.historical_ticket_messages where historical_ticket_id=ticket;
   update public.historical_tickets set content_hash=fingerprint,resolved=item->>'status'='resolved',
    source_status=item->>'status',source_verified=(item->>'is_verified')::boolean,
    metadata=item-'messages',ingestion_status='needs_reprocessing' where id=ticket;
   r.updated:=r.updated+1;
  end if;
  insert into public.historical_ticket_messages(historical_ticket_id,sequence_no,speaker,body,sent_at)
  select ticket,m.sequence_no,m.speaker,m.body,m."timestamp"
  from jsonb_to_recordset(item->'messages') as m(sequence_no int,speaker text,body text,"timestamp" timestamptz);
 end loop;
 update public.ingestion_runs set inserted=r.inserted,updated=r.updated,skipped=r.skipped,completed_at=clock_timestamp()
 where id=r.id returning * into r;
 insert into public.audit_events(actor_id,action,resource_id) values(auth.uid(),'history.import',r.id);
 return to_jsonb(r)-'actor_id'-'completed_at';
end $$;
revoke all on function public.import_history(text,jsonb,jsonb), public.ingestion_summary() from public,anon;
grant execute on function public.import_history(text,jsonb,jsonb), public.ingestion_summary() to authenticated;
notify pgrst, 'reload schema';
commit;
