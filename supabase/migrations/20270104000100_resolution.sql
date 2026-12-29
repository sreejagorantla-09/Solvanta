begin;
alter table public.ai_suggestions add column assessment jsonb;
create table public.resolution_events(
 id uuid primary key default gen_random_uuid(), ticket_id uuid not null references public.tickets,
 suggestion_id uuid references public.ai_suggestions, actor_id uuid not null references public.profiles,
 kind text not null, message_id uuid references public.ticket_messages,
 created_at timestamptz not null default clock_timestamp());
create index resolution_latest on public.resolution_events(ticket_id,created_at desc);
alter table public.resolution_events enable row level security;
revoke all on public.resolution_events from public,anon,authenticated;
alter table public.resolution_feedback add column resolution_id uuid references public.resolution_events;
alter table public.resolution_feedback alter column created_at set default clock_timestamp();
alter table public.ai_suggestions alter column created_at set default clock_timestamp();
alter table public.historical_tickets add column origin_resolution uuid unique references public.resolution_events;

-- Preserve existing ticket permissions and state transitions.
alter function public.ticket_command(text,uuid,jsonb) rename to ticket_command_v3;
revoke all on function public.ticket_command_v3 from public,anon,authenticated;
create function public.ticket_command(op text,target uuid,data jsonb)
returns uuid language plpgsql security definer set search_path='' as $$
declare tid uuid; ev uuid;
begin
 if op='feedback' then
   perform from public.tickets where id=target and customer_id=auth.uid() and status='awaiting_customer' for update;
   if not found or length(data->>'comment')>1000 then raise sqlstate 'PT409'; end if;
 end if;
 tid:=public.ticket_command_v3(op,target,data);
 if op='feedback' then
   select e.id into ev from public.resolution_events e where e.ticket_id=tid
     and e.kind in ('approve','edit','auto','manual') and e.message_id=(
       select id from public.ticket_messages where ticket_id=tid order by created_at desc,id desc limit 1)
     order by e.created_at desc limit 1;
   update public.resolution_feedback set comment=nullif(btrim(data->>'comment'),''),resolution_id=ev
    where id=(select id from public.resolution_feedback where ticket_id=tid and author_id=auth.uid()
     order by created_at desc,id desc limit 1);
 end if;
 if op='reopen' or (op='feedback' and data->>'resolved'='false') then
   update public.historical_tickets set source_verified=false,source_status='reopened',resolved=false
    where origin_resolution in (select id from public.resolution_events where ticket_id=tid);
   update public.knowledge_records set is_verified=false where source_ticket_id in
    (select id from public.historical_tickets where origin_resolution in
     (select id from public.resolution_events where ticket_id=tid));
   insert into public.resolution_events(ticket_id,actor_id,kind) values(tid,auth.uid(),'reopened');
 end if;
 return tid;
end $$;
revoke all on function public.ticket_command from public,anon;
grant execute on function public.ticket_command to authenticated;

revoke all on function public.suggestion_job from public,anon,authenticated;
create function public.resolution_job(action text,version_tag text,engine text,triage_engine text,
 generator text,target uuid,expected text default null,payload jsonb default null,hits jsonb default '[]',
 assessment jsonb default null)
returns jsonb language plpgsql security definer set search_path='' as $$
declare
 t public.tickets; s public.ai_suggestions; rec jsonb; sid uuid;
 op text:=action; note text:=btrim(payload->>'body'); mid uuid; q text;
 ev public.resolution_events; fb public.resolution_feedback; hist uuid;
begin
 if solvanta_private.my_role() is distinct from 'agent' or not exists(
   select from solvanta_private.privacy_worker where credential::text=
   (current_setting('request.headers',true)::jsonb->>'x-privacy-worker'))
 then raise insufficient_privilege; end if;
 select * into t from public.tickets where id=target and assigned_agent_id=auth.uid() for update;
 if not found then raise insufficient_privilege; end if;
 select * into ev from public.resolution_events where ticket_id=target order by created_at desc limit 1;
 select * into fb from public.resolution_feedback where ticket_id=target order by created_at desc limit 1;
 if action in ('outcome','publish') then
   if t.status not in ('resolved','closed') then raise sqlstate 'PT409'; end if;
   select id into hist from public.historical_tickets where origin_resolution=ev.id;
   if fb.resolved is true and fb.resolution_id=ev.id and hist is null
      and t.priority<>'critical' and not exists(select from public.escalations where ticket_id=target)
      and not exists(select from public.resolution_events where ticket_id=target and kind='reopened')
   then select body into note from public.ticket_messages where id=ev.message_id;
   else note:=null; end if;
   if action='outcome' then
     return jsonb_build_object('revision',t.updated_at::text,'category',t.category,'published',hist is not null,
      'confirmed',fb.resolved,'comment',fb.comment,'candidate',note,'kind',ev.kind,
      'source',(select body from solvanta_private.triage_source where id=target));
   end if;
   if note is null or expected is distinct from t.updated_at::text or payload->>'step' is null
     then raise sqlstate 'PT409'; end if;
   insert into public.historical_tickets(source_id,content_hash,resolved,source_status,source_verified,
     origin_resolution,metadata)
   values('LIVE-'||ev.id,encode(sha256(convert_to(payload::text,'UTF8')),'hex'),true,'resolved',true,ev.id,
    jsonb_build_object('subject',payload->>'subject','product',payload->>'product',
    'product_version',payload->>'product_version','operating_system',payload->>'operating_system',
    'category',t.category,'subtype','Reviewed outcome','priority',t.priority,'verification_sequence',3,
    'error_codes',case when payload->>'error_code'='' then '[]'::jsonb else jsonb_build_array(upper(payload->>'error_code')) end))
    returning id into hist;
   insert into public.historical_ticket_messages(historical_ticket_id,sequence_no,speaker,body)
    values(hist,1,'customer',payload->>'symptoms'),(hist,2,'agent','Please '||(payload->>'step')),
      (hist,3,'customer','Confirmed: the issue is resolved.');
   insert into public.audit_events(actor_id,resource_id,action) values(auth.uid(),hist,'resolution.publish');
   return jsonb_build_object('id',target);
 end if;
 if t.status in ('resolved','closed') then raise sqlstate 'PT409'; end if;
 if action='source' then
   return public.suggestion_job(action,version_tag,engine,triage_engine,generator,target)
     ||jsonb_build_object('first_contact',ev.id is null and t.status='in_progress'
       and t.priority in ('low','medium') and t.category not in ('Authentication','Payment','Security'));
 elsif action='read' then
   rec:=public.suggestion_job(action,version_tag,engine,triage_engine,generator,target);
   select * into s from public.ai_suggestions where id=(rec#>>'{current,id}')::uuid;
   if s.review_status='pending' then
     rec:=jsonb_set(rec,'{current,assessment}',coalesce(s.assessment,'null'));
   else rec:=jsonb_set(rec,'{current}','null'); end if;
   return rec||jsonb_build_object('revision',t.updated_at::text,'feedback',fb.comment,'resolved',fb.resolved,
    'queues',(select coalesce(jsonb_agg(distinct queue),'[]') from public.escalations
       where ticket_id=target and handled_at is null),
    'events',(select coalesce(jsonb_agg(x),'[]') from (select e.kind,e.created_at,a.assessment->>'reason' reason
       from public.resolution_events e left join public.ai_suggestions a on a.id=e.suggestion_id
       where e.ticket_id=target order by e.created_at desc limit 10) x));
 elsif action='save' then
   rec:=public.suggestion_job(action,version_tag,engine,triage_engine,generator,target,expected,payload,hits);
   sid:=(rec->>'id')::uuid;
   if assessment->>'decision' is null then raise invalid_parameter_value; end if;
   update public.ai_suggestions set decision=resolution_job.assessment->>'decision',assessment=resolution_job.assessment
    where id=sid returning * into s;
   if s.decision='human_review' then return rec; end if;
   if s.decision='escalation' then op:='escalate';
   else
     if t.status<>'in_progress' or t.priority not in ('low','medium') or t.category in ('Authentication','Payment','Security')
       or s.response->>'status' is distinct from 'draft' or coalesce((assessment->>'score')::int,0)<90
       or not exists(select from public.triage_assessments a where a.id=(
         select id from public.triage_assessments where ticket_id=target order by created_at desc limit 1)
         and a.prediction->>'confidence'='Strong' and a.prediction->>'review'='false'
         and a.prediction->>'priority' in ('low','medium')
         and a.prediction->>'category' in ('Performance','General inquiry','Notifications'))
       or assessment->>'eligible' is distinct from 'true'
       or lower(rtrim(s.response#>>'{proposed_steps,0}','.')) not in
          ('select standard preview mode','enable reduced motion','open downloads and sort by date','filter the report to this month')
       or exists(select from public.resolution_events where ticket_id=target)
       or (select count(*) from public.ticket_messages where ticket_id=target)<>1
       then raise sqlstate 'PT409'; end if;
     op:='auto'; note:=s.response->>'reply';
   end if;
 elsif action in ('approve','edit','reject') then
   rec:=public.suggestion_job('read',version_tag,engine,triage_engine,generator,target);
   sid:=(rec#>>'{current,id}')::uuid;
   select * into s from public.ai_suggestions where id=sid;
   if sid is null or sid::text is distinct from expected or s.review_status<>'pending'
     or s.decision is distinct from 'human_review' or s.response->>'status' is distinct from 'draft'
     or (rec->>'risk')::boolean then raise sqlstate 'PT409'; end if;
   if action='approve' then note:=s.response->>'reply'; end if;
   if action='edit' and note=s.response->>'reply' then op:='approve'; end if;
 elsif action in ('manual','request','escalate','handle') then
   if expected::timestamptz is distinct from t.updated_at then raise sqlstate 'PT409'; end if;
 else raise invalid_parameter_value; end if;

 if op='escalate' then
   q:=case when action='save' then 'Manual Review' else payload->>'queue' end;
   if q is null or q not in ('Manual Review','Security Team','Billing Support','Technical Support')
     then raise invalid_parameter_value; end if;
   if not exists(select from public.escalations where ticket_id=target and handled_at is null
     and (action='save' or queue=q)) then
     insert into public.escalations(ticket_id,queue,reason)
       values(target,q,coalesce(assessment->>'reason','Agent referral'));
   end if;
 elsif op='handle' then
   update public.escalations set handled_at=clock_timestamp() where ticket_id=target and handled_at is null;
   if not found then raise sqlstate 'PT409'; end if;
 elsif op<>'reject' then
   if note is null or length(note)>20000 or note !~ '[^[:space:]]' then raise invalid_parameter_value; end if;
   insert into public.ticket_messages(ticket_id,author_id,body) values(target,auth.uid(),note) returning id into mid;
 end if;
 if sid is not null then
   update public.ai_suggestions set review_status=op,
     reviewer_id=case when action<>'save' then auth.uid() end where id=sid;
 end if;
 update public.tickets set status=case when mid is not null then 'awaiting_customer' when op='reject' then status else 'in_progress' end
   where id=target;
 insert into public.resolution_events(ticket_id,suggestion_id,actor_id,kind,message_id)
    values(target,sid,auth.uid(),op,mid);
 insert into public.audit_events(actor_id,resource_id,action)
    values(auth.uid(),target,'resolution.'||op);
 return jsonb_build_object('id',target,'outcome',op);
end $$;
revoke all on function public.resolution_job from public,anon;
grant execute on function public.resolution_job to authenticated;
create function public.open_referrals()
returns table(id uuid,reference bigint,priority text,created_at timestamptz,support_queue text)
language sql stable security definer set search_path='' as $$
 select t.id,t.reference,t.priority,t.created_at,string_agg(distinct e.queue,', ')
 from public.tickets t join public.escalations e on e.ticket_id=t.id
 where solvanta_private.my_role()='agent' and t.assigned_agent_id=auth.uid()
   and e.handled_at is null and t.status not in ('resolved','closed')
 group by t.id order by t.updated_at desc,t.id
$$;
revoke all on function public.open_referrals from public,anon;
grant execute on function public.open_referrals to authenticated;
notify pgrst,'reload schema';
commit;
