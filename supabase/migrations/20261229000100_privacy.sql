begin;
-- Dedicated worker credential. Only the database owner can read this private table.
create table solvanta_private.privacy_worker (
 singleton boolean primary key default true check(singleton),
 credential uuid not null default gen_random_uuid()
);
revoke all on solvanta_private.privacy_worker from public,anon,authenticated;
insert into solvanta_private.privacy_worker default values;

create table public.sanitization_runs (
 id uuid primary key default gen_random_uuid(), actor_id uuid not null references public.profiles,
 scope text not null check(scope in ('historical','live')), policy_version text not null,
 started_at timestamptz not null default now(), completed_at timestamptz
);
create index privacy_recent on public.sanitization_runs(started_at desc);

create table public.sanitized_records (
 id uuid primary key default gen_random_uuid(),
 historical_ticket_id uuid references public.historical_tickets on delete cascade,
 historical_message_id uuid references public.historical_ticket_messages on delete cascade,
 ticket_id uuid references public.tickets on delete cascade,
 ticket_message_id uuid references public.ticket_messages on delete cascade,
 check(num_nonnulls(historical_ticket_id,historical_message_id,ticket_id,ticket_message_id)=1),
 kind text generated always as (case when historical_ticket_id is not null then 'history'
  when historical_message_id is not null then 'history_message'
  when ticket_id is not null then 'live' else 'live_message' end) stored,
 source_id uuid generated always as (coalesce(historical_ticket_id,historical_message_id,ticket_id,ticket_message_id)) stored,
 unique(kind,source_id), source_fingerprint text not null, policy_version text not null,
 sanitized_text text, entity_counts jsonb not null, status text not null check(status in ('passed','quarantined','failed')),
 check((status='passed')=(sanitized_text is not null)),
 created_at timestamptz not null default now(), updated_at timestamptz not null default now()
);

-- Each event starts as a work item. No raw values or exception strings are stored.
create table public.sanitization_events (
 run_id uuid references public.sanitization_runs not null, kind text not null, source_id uuid not null,
 record_id uuid references public.sanitized_records on delete set null,
 source_fingerprint text not null, outcome text not null check(outcome in ('pending','skipped','passed','quarantined','failed')),
 reason_code text, entity_counts jsonb not null default '{}', created_at timestamptz not null default now(),
 primary key(run_id,kind,source_id)
);
create index privacy_pending on public.sanitization_events(run_id,outcome);
create index privacy_record on public.sanitization_events(record_id);
alter table public.sanitized_records enable row level security;
alter table public.sanitization_runs enable row level security;
alter table public.sanitization_events enable row level security;
revoke all on public.sanitized_records, public.sanitization_runs, public.sanitization_events from public, anon, authenticated;

create view solvanta_private.privacy_sources as
 select s.*,encode(sha256(convert_to(s.body,'UTF8')),'hex') fingerprint from (
 select 'historical' as scope,'history_message' as kind,id,body from public.historical_ticket_messages
 union all select 'live','live_message',id,body from public.ticket_messages
 union all select 'historical','history',id,concat_ws(E'\n',metadata->>'subject',metadata->>'product',
 metadata->>'product_version',metadata->>'operating_system',metadata->>'category',metadata->>'subtype',
 metadata->>'error_codes') from public.historical_tickets
 union all select 'live','live',id,concat_ws(E'\n',subject,description,product,product_version,operating_system,error_code,category)
 from public.tickets) s;
revoke all on solvanta_private.privacy_sources from public,anon,authenticated;

create view solvanta_private.privacy_progress as
 select r.*,count(e.run_id) total,count(*) filter(where e.outcome='pending') pending,
 count(*) filter(where e.outcome='passed') passed,count(*) filter(where e.outcome='skipped') skipped,
 count(*) filter(where e.outcome='quarantined') quarantined,count(*) filter(where e.outcome='failed') failed
 from public.sanitization_runs r left join public.sanitization_events e on r.id=e.run_id group by r.id;
revoke all on solvanta_private.privacy_progress from public,anon,authenticated;

create function public.privacy_job(action text, version_tag text, job uuid default null,
 selection text default null, batch jsonb default null, page_no integer default 1)
returns jsonb language plpgsql security definer set search_path='' as $$
declare
 actor uuid:=auth.uid();
 row_data jsonb;
 rid uuid;
 state text;
 work_id uuid:=job;
 pos integer:=(page_no-1)*20;
begin
 if solvanta_private.my_role() is distinct from 'admin' or
   (current_setting('request.headers',true)::jsonb->>'x-privacy-worker')
     is distinct from (select credential::text from solvanta_private.privacy_worker where singleton)
   or not exists(select 1 from solvanta_private.privacy_worker) then
  raise insufficient_privilege;
 end if;
 if action='list' then
  return (select coalesce(jsonb_agg(to_jsonb(x)-'actor_id'),'[]') from
    (select * from solvanta_private.privacy_progress order by started_at desc limit 20 offset pos) x);
 elsif action='summary' then
  return (select jsonb_build_object('total',count(*),'passed',count(*) filter(where status='passed'),
    'blocked',count(*) filter(where status in ('quarantined','failed')),
    'pending',count(*) filter(where status is null),
    'counts',(select coalesce(jsonb_object_agg(k,n),'{}') from (
      select d.key k,sum(d.value::int) n from public.sanitized_records z
      join solvanta_private.privacy_sources src on src.kind=z.kind and src.id=z.source_id and src.fingerprint=z.source_fingerprint
      cross join lateral jsonb_each_text(z.entity_counts) d where z.policy_version=version_tag group by d.key) sums))
    from solvanta_private.privacy_sources s left join public.sanitized_records r
    on r.kind=s.kind and r.source_id=s.id and r.policy_version=version_tag and r.source_fingerprint=s.fingerprint);
 elsif action in ('quarantine','samples') then
  return (select coalesce(jsonb_agg(x),'[]') from (
   select r.id,r.kind,r.status,r.sanitized_text,r.entity_counts from public.sanitized_records r
   join solvanta_private.privacy_sources s on r.kind=s.kind and r.source_id=s.id and s.fingerprint=r.source_fingerprint
   where r.policy_version=version_tag and (r.status='passed')=(action='samples')
   order by r.updated_at desc,r.id limit 20 offset pos) x);
 elsif action='start' then
  insert into public.sanitization_runs(actor_id,scope,policy_version) values(actor,selection,version_tag) returning id into work_id;
  insert into public.sanitization_events(run_id,kind,source_id,source_fingerprint,outcome,record_id)
  select work_id,s.kind,s.id,s.fingerprint,case when r.id is null then 'pending' else 'skipped' end,r.id
  from solvanta_private.privacy_sources s left join public.sanitized_records r on
   r.kind=s.kind and r.source_id=s.id and r.source_fingerprint=s.fingerprint
   and r.policy_version=version_tag and r.status='passed' where s.scope=selection;
  insert into public.audit_events(actor_id,action,resource_id) values(actor,'privacy.start',work_id);
 elsif action in ('read','next','save') then
  perform 1 from public.sanitization_runs where id=job and actor_id=actor and policy_version=version_tag for update;
  if not found then raise no_data_found; end if;
  if action='next' then
   return (select coalesce(jsonb_agg(x),'[]') from (
    select e.kind,e.source_id,s.body from public.sanitization_events e
    left join solvanta_private.privacy_sources s on s.kind=e.kind and s.id=e.source_id and s.fingerprint=e.source_fingerprint
    where e.run_id=job and e.outcome='pending' order by e.kind,e.source_id limit 40) x);
  elsif action='save' then
   if jsonb_array_length(batch)>40 then raise insufficient_privilege; end if;
   for row_data in select value from jsonb_array_elements(batch) loop
    rid:=null;
    state:=row_data->>'status';
    insert into public.sanitized_records(historical_ticket_id,historical_message_id,ticket_id,ticket_message_id,
       source_fingerprint,policy_version,sanitized_text,entity_counts,status)
    select case when e.kind='history' then e.source_id end,case when e.kind='history_message' then e.source_id end,
       case when e.kind='live' then e.source_id end,case when e.kind='live_message' then e.source_id end,
       e.source_fingerprint,version_tag,row_data->>'text',row_data->'counts',state
    from public.sanitization_events e join solvanta_private.privacy_sources s
     on s.kind=e.kind and s.id=e.source_id and s.fingerprint=e.source_fingerprint
    where e.run_id=job and e.kind=row_data->>'kind' and e.source_id=(row_data->>'source_id')::uuid and e.outcome='pending'
    on conflict(kind,source_id) do update set sanitized_text=excluded.sanitized_text,
     source_fingerprint=excluded.source_fingerprint,policy_version=excluded.policy_version,
     entity_counts=excluded.entity_counts,status=excluded.status,updated_at=now() returning id into rid;
    update public.sanitization_events set record_id=rid,outcome=case when rid is null then 'failed' else state end,
      reason_code=case when rid is null then 'source_changed' else row_data->>'reason' end,entity_counts=row_data->'counts'
     where run_id=job and kind=row_data->>'kind' and source_id=(row_data->>'source_id')::uuid and outcome='pending';
   end loop;
  end if;
 else raise insufficient_privilege;
 end if;
 update public.sanitization_runs set completed_at=clock_timestamp() where id=work_id and completed_at is null
  and not exists(select from public.sanitization_events where run_id=work_id and outcome='pending');
 return (select to_jsonb(p)-'actor_id' from solvanta_private.privacy_progress p where id=work_id);
end $$;
revoke all on function public.privacy_job(text,text,uuid,text,jsonb,integer) from public,anon;
grant execute on function public.privacy_job(text,text,uuid,text,jsonb,integer) to authenticated;
notify pgrst,'reload schema';
commit;
