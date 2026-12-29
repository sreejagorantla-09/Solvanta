begin;
alter table public.knowledge_records
 add column hypothesis text, add column proposal text,
 add column failed_attempts jsonb not null default '[]',
 add column revision text, add column extractor text,
 add column extracted_at timestamptz;
revoke all on public.knowledge_records from public,anon,authenticated;

-- A missing, stale or blocked turn excludes its entire conversation.
create function solvanta_private.threads(policy text)
returns table(id uuid, revision text, details text, priority text, source_status text,
 source_verified boolean, verification_sequence integer, messages jsonb)
language sql stable set search_path='' as $$
 with clean as materialized (
   select r.kind,r.source_id,r.sanitized_text
   from public.sanitized_records r join solvanta_private.privacy_sources s
     on s.kind=r.kind and s.id=r.source_id and s.fingerprint=r.source_fingerprint
   where r.policy_version=policy and r.status='passed' and s.scope='historical'
 ), conversations as (
   select m.historical_ticket_id, jsonb_agg(jsonb_build_object('id',m.id,'speaker',m.speaker,
     'sequence_no',m.sequence_no,'text',c.sanitized_text) order by m.sequence_no) turns
   from public.historical_ticket_messages m left join clean c
     on c.kind='history_message' and c.source_id=m.id
   group by m.historical_ticket_id having count(*)=count(c.source_id)
    and min(m.sequence_no)=1 and max(m.sequence_no)=count(*)
 )
 select h.id,encode(sha256(convert_to(jsonb_build_array(policy,h.content_hash,d.sanitized_text,
   h.source_status,h.source_verified,v.turns)::text,'UTF8')),'hex'),
   d.sanitized_text,h.metadata->>'priority',h.source_status,h.source_verified,
   (h.metadata->>'verification_sequence')::integer,v.turns
 from public.historical_tickets h join conversations v on v.historical_ticket_id=h.id
 join clean d on d.kind='history' and d.source_id=h.id
 where h.metadata->>'priority' in ('low','medium','high','critical')
$$;
revoke all on function solvanta_private.threads(text) from public,anon,authenticated;

create function public.knowledge_job(action text,version_tag text,engine text,
 batch jsonb default null,page_no integer default 1,filter_by text default 'all',ticket uuid default null)
returns jsonb language plpgsql security definer set search_path='' as $$
declare n int;
begin
 if solvanta_private.my_role() is distinct from 'admin' or not exists(
   select 1 from solvanta_private.privacy_worker where credential::text=
   (current_setting('request.headers',true)::jsonb->>'x-privacy-worker')
 ) then raise insufficient_privilege; end if;

 if action='next' then
  return (select coalesce(jsonb_agg(x),'[]') from (
    select t.* from solvanta_private.threads(version_tag) t
    where not exists(select 1 from public.knowledge_records k where k.source_ticket_id=t.id
     and k.revision=t.revision and k.extractor=engine)
    order by t.id limit 20) x);
 elsif action='save' then
  if jsonb_array_length(batch) not between 1 and 20 then raise invalid_parameter_value; end if;
  insert into public.knowledge_records as k(source_ticket_id,issue,symptoms,root_cause,hypothesis,
   resolution,proposal,failed_attempts,verification,product,product_version,operating_system,
   error_codes,category,severity,is_verified,provenance,revision,extractor,extracted_at)
  select t.id,b.issue,b.symptoms,b.root_cause,b.hypothesis,b.resolution,b.proposal,b.failed_attempts,
   b.verification,b.product,b.product_version,b.operating_system,coalesce(b.error_codes,'{}'),
   b.category,t.priority,b.is_verified,b.provenance,t.revision,engine,now()
  from jsonb_to_recordset(batch) as b(id uuid,revision text,issue text,symptoms text,root_cause text,
   hypothesis text,resolution text,proposal text,failed_attempts jsonb,verification text,product text,
   product_version text,operating_system text,error_codes text[],category text,is_verified boolean,provenance jsonb)
  join solvanta_private.threads(version_tag) t on t.id=b.id and t.revision=b.revision
  where not b.is_verified or (t.source_verified and t.source_status='resolved'
   and t.verification_sequence=jsonb_array_length(t.messages)
   and t.messages->-1->>'speaker'='customer' and t.messages->-1->>'text'=b.verification
   and b.provenance->'outcome'->>0=t.messages->-1->>'id'
   and exists(select from jsonb_array_elements(t.messages) m where m->>'speaker'='agent'
     and m->>'id'=b.provenance->'resolution'->>0 and strpos(m->>'text',b.resolution)>0))
  on conflict(source_ticket_id) do update set
   (issue,symptoms,root_cause,hypothesis,resolution,proposal,failed_attempts,verification,product,
    product_version,operating_system,error_codes,category,severity,is_verified,provenance,revision,extractor,extracted_at,embedding_model)
   =(excluded.issue,excluded.symptoms,excluded.root_cause,excluded.hypothesis,excluded.resolution,
     excluded.proposal,excluded.failed_attempts,excluded.verification,excluded.product,excluded.product_version,
     excluded.operating_system,excluded.error_codes,excluded.category,excluded.severity,excluded.is_verified,
     excluded.provenance,excluded.revision,excluded.extractor,now(),null)
   where k.revision is distinct from excluded.revision or k.extractor is distinct from excluded.extractor;
  get diagnostics n=row_count;
  insert into public.audit_events(actor_id,action) values(auth.uid(),'knowledge.batch.'||n);
  return to_jsonb(n);
 elsif action='evidence' then
  return (select t.messages from solvanta_private.threads(version_tag) t join public.knowledge_records k
    on k.source_ticket_id=t.id and k.revision=t.revision and k.extractor=engine where t.id=ticket);
 elsif action='list' then
  return (with eligible as materialized (select id,revision from solvanta_private.threads(version_tag)),
   current_records as materialized (select k.* from eligible t join public.knowledge_records k
    on k.source_ticket_id=t.id and k.revision=t.revision and k.extractor=engine),
   filtered as (select * from current_records where filter_by='all' or is_verified=(filter_by='verified'))
   select jsonb_build_object('total',(select count(*) from public.historical_tickets),
    'eligible',(select count(*) from eligible),'extracted',(select count(*) from current_records),
    'verified',(select count(*) from current_records where is_verified),'matches',(select count(*) from filtered),
    'history',(select coalesce(jsonb_agg(a),'[]') from (select e.action,e.created_at from public.audit_events e
      where e.action like 'knowledge.batch.%' order by e.created_at desc limit 10) a),
    'records',(select coalesce(jsonb_agg(x),'[]') from (select * from filtered
      order by issue,id limit 15 offset (page_no-1)*15) x)));
 end if;
 raise invalid_parameter_value;
end $$;
revoke all on function public.knowledge_job from public,anon,authenticated;
grant execute on function public.knowledge_job to authenticated;
commit;
