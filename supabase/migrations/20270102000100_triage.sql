begin;
create table public.triage_assessments (
 id uuid primary key default gen_random_uuid(), ticket_id uuid not null references public.tickets,
 revision text not null, policy text not null, engine text not null,
 prediction jsonb not null, created_at timestamptz not null default clock_timestamp(),
 reviewed_by uuid references public.profiles, reviewed_at timestamptz, decision jsonb,
 check (prediction->>'priority' in ('low','medium','high','critical')),
 check (prediction->>'queue' in ('Account Support','Security Team','Technical Support',
   'Urgent Technical Support','General Support','Billing Support','Manual Review'))
);
create index triage_history on public.triage_assessments(ticket_id,created_at desc);
alter table public.triage_assessments enable row level security;
revoke all on public.triage_assessments from public,anon,authenticated;

-- Fingerprint customer evidence only. Staff notes and agent edits are not customer input.
create view solvanta_private.triage_source as
 select id,body,encode(sha256(convert_to(body::text,'UTF8')),'hex') revision from (
  select t.id,jsonb_build_object('subject',t.subject,'technical',jsonb_build_object(
   'product',t.product,'product_version',t.product_version,'operating_system',t.operating_system,
   'error_code',t.error_code),'messages',coalesce((select jsonb_agg(m.body order by m.created_at,m.id)
   from public.ticket_messages m where m.ticket_id=t.id and m.author_id=t.customer_id),
   jsonb_build_array(t.description))) body from public.tickets t
 ) s;
revoke all on solvanta_private.triage_source from public,anon,authenticated;

create function public.triage_job(action text,version_tag text,engine text,target uuid,
 expected text default null,payload jsonb default null,assessment uuid default null)
returns jsonb language plpgsql security definer set search_path='' as $$
declare
 actor uuid:=auth.uid();
 who text:=solvanta_private.my_role();
 t public.tickets;
 a public.triage_assessments;
 src solvanta_private.triage_source;
 chosen jsonb;
begin
 if not exists(select from solvanta_private.privacy_worker where credential::text=
   (current_setting('request.headers',true)::jsonb->>'x-privacy-worker'))
 then raise insufficient_privilege; end if;
 select * into t from public.tickets where id=target and
  ((who='agent' and assigned_agent_id=actor) or
   (who='customer' and customer_id=actor and action in ('source','save'))) for update;
 if not found then raise insufficient_privilege; end if;
 select * into src from solvanta_private.triage_source where id=target;
 select * into a from public.triage_assessments where ticket_id=target order by created_at desc limit 1;
 if action='read' then
  return jsonb_build_object('current',case when a.revision=src.revision and a.policy=version_tag
    and a.engine=engine then to_jsonb(a)-'reviewed_by' end,
    'history',(select coalesce(jsonb_agg(x),'[]') from (
      select id,created_at,decision,prediction->>'category' category,prediction->>'priority' priority
      from public.triage_assessments where ticket_id=target order by created_at desc limit 10) x));
 end if;
 if t.status in ('closed','resolved') then raise sqlstate 'PT409'; end if;
 if action='source' then
   return jsonb_build_object('revision',src.revision,'source',src.body,'previous',a.id,
     'fresh',coalesce(a.revision=src.revision and a.policy=version_tag and a.engine=engine,false));
 end if;
 if expected is distinct from src.revision or assessment is distinct from a.id then raise sqlstate 'PT409'; end if;
 if action='save' then
  if payload->>'privacy' not in ('passed','blocked') or
     not (payload ?& array['category','priority','queue','severity','privacy','escalate','risk_flags'])
     then raise invalid_parameter_value; end if;
  if (payload->>'escalate')::boolean then
   if not exists(select from public.escalations where ticket_id=target and handled_at is null
                  and queue=payload->>'queue') then
    insert into public.escalations(ticket_id,reason,queue)
      values(target,(payload->'risk_flags')::text,payload->>'queue');
   end if;
  end if;
  insert into public.triage_assessments(ticket_id,revision,policy,engine,prediction)
   values(target,expected,version_tag,engine,payload);
 elsif action in ('accept','override') and who='agent' then
  if a.id is null or a.decision is not null or a.policy<>version_tag or a.engine<>engine then
    raise sqlstate 'PT409'; end if;
  chosen:=case when action='accept' then a.prediction else payload end;
  if (a.prediction->>'escalate')::boolean and (chosen->>'priority'<>a.prediction->>'priority'
     or chosen->>'category'<>a.prediction->>'category') then raise insufficient_privilege; end if;
  perform public.ticket_command('edit',target,jsonb_build_object('category',chosen->>'category','priority',chosen->>'priority'));
  update public.triage_assessments set reviewed_by=actor,reviewed_at=now(),
    decision=jsonb_build_object('action',action,'category',chosen->>'category','priority',chosen->>'priority',
     'queue',chosen->>'queue') where id=a.id;
 else raise insufficient_privilege;
 end if;
 insert into public.audit_events(actor_id,resource_id,action) values(actor,target,'triage.'||action);
 return jsonb_build_object('id',target);
end $$;

-- No customer text in the unassigned queue. Do not change the actual assignment.
create function public.triage_queue(version_tag text,engine text)
returns table(id uuid,reference bigint,priority text,created_at timestamptz,support_queue text,
 recommended_priority text,escalated boolean)
language sql stable security definer set search_path='' as $$
 select t.id,t.reference,t.priority,t.created_at,a.prediction->>'queue',a.prediction->>'priority',
   coalesce((a.prediction->>'escalate')::boolean,false)
 from public.tickets t join solvanta_private.triage_source s on s.id=t.id
 left join lateral (select z.prediction from public.triage_assessments z
   where z.ticket_id=t.id and z.revision=s.revision and z.policy=version_tag and z.engine=engine
   order by z.created_at desc limit 1) a on true
 where solvanta_private.my_role()='agent' and t.assigned_agent_id is null and t.status='open'
 order by 7 desc,case a.prediction->>'priority' when 'critical' then 0 when 'high' then 1
   when 'low' then 3 else 2 end,t.created_at,t.id
$$;
revoke all on function public.triage_job,public.triage_queue from public,anon,authenticated;
grant execute on function public.triage_job,public.triage_queue to authenticated;
notify pgrst,'reload schema';
commit;
