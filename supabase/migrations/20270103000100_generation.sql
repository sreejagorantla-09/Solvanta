begin;
alter table public.ai_suggestions add column generation_revision text,
 add column generated_by uuid references public.profiles;
create index suggestions_latest on public.ai_suggestions(ticket_id,created_at desc);
revoke all on public.ai_suggestions,public.retrieval_results from public,anon,authenticated;

-- Small demo catalogue: invalidate even when another compatible case arrives.
create function public.suggestion_job(action text,version_tag text,engine text,triage_engine text,
 generator text,target uuid,expected text default null,payload jsonb default null,hits jsonb default '[]')
returns jsonb language plpgsql security definer set search_path='' as $$
declare
 t public.tickets;
 src solvanta_private.triage_source;
 a public.triage_assessments;
 latest public.ai_suggestions;
 rev text;
 catalogue text;
 risk boolean;
 turns jsonb;
 history jsonb;
begin
 if solvanta_private.my_role() is distinct from 'agent' or not exists(
   select from solvanta_private.privacy_worker where credential::text=
   (current_setting('request.headers',true)::jsonb->>'x-privacy-worker'))
 then raise insufficient_privilege; end if;
 select * into t from public.tickets where id=target and assigned_agent_id=auth.uid() for update;
 if not found then raise insufficient_privilege; end if;
 if t.status in ('resolved','closed') then raise sqlstate 'PT409'; end if;
 select * into src from solvanta_private.triage_source where id=target;
 select * into a from public.triage_assessments where ticket_id=target
   order by created_at desc limit 1;
 if a.revision is distinct from src.revision or a.policy is distinct from version_tag
    or a.engine is distinct from triage_engine then a:=null; end if;
 risk:=exists(select from public.escalations where ticket_id=target and handled_at is null)
   or coalesce((a.prediction->>'escalate')::boolean,false)
   or t.priority='critical' or t.category='Security';
 select coalesce(jsonb_agg(m.body order by m.created_at,m.id),'[]') into turns
  from public.ticket_messages m where m.ticket_id=target;
 select string_agg(concat_ws('|',i.knowledge_id,i.source_revision,i.input_hash,k.updated_at,
    e.model_name,e.model_revision,e.generated_at),',' order by i.knowledge_id)
 into catalogue from solvanta_private.embedding_inputs(version_tag,engine) i
 join public.knowledge_records k on k.id=i.knowledge_id
 left join public.knowledge_embeddings e on e.knowledge_id=i.knowledge_id;
 rev:=encode(sha256(convert_to(jsonb_build_array(src.revision,turns,t.updated_at,a.id,a.decision,
   risk,catalogue,version_tag,engine,triage_engine,generator)::text,'UTF8')),'hex');
 if action='source' then
   return jsonb_build_object('revision',rev,'risk',risk,'triage',a.prediction,
     'decision',a.decision,'source',src.body,'turns',turns);
 elsif action='read' then
   select * into latest from public.ai_suggestions where ticket_id=target order by created_at desc limit 1;
   select coalesce(jsonb_agg(x),'[]') into history from (
     select id,created_at,response->>'status' status,response->>'method' method
     from public.ai_suggestions where ticket_id=target order by created_at desc limit 10) x;
   return jsonb_build_object('history',history,'risk',risk,'triaged',a.id is not null,
     'current',case when latest.generation_revision=rev then
      jsonb_build_object('id',latest.id,'response',latest.response,'created_at',latest.created_at,
       'matches',(select coalesce(jsonb_agg(r.explanation order by r.rank),'[]')
        from public.retrieval_results r where r.suggestion_id=latest.id)) end);
 elsif action='save' then
   if expected is distinct from rev then raise sqlstate 'PT409'; end if;
   if payload is null or jsonb_array_length(hits)>5 or
     coalesce(payload->>'status','') not in ('draft','insufficient','conflict','blocked','escalated')
     or (risk and payload->>'status'<>'escalated') then raise invalid_parameter_value; end if;
   if payload->>'status'='draft' then
     if a.id is null or a.prediction->>'privacy' is distinct from 'passed'
       or coalesce(jsonb_array_length(payload->'source_ticket_ids'),0)<>1
       or coalesce(jsonb_array_length(payload->'proposed_steps'),0)<>1
       or not exists (
        select from jsonb_array_elements(hits) h
        join public.knowledge_records k on k.id=(h->>'id')::uuid
        join public.historical_tickets ht on ht.id=k.source_ticket_id
        join solvanta_private.embedding_inputs(version_tag,engine) i on i.knowledge_id=k.id
        where ht.source_id=payload->'source_ticket_ids'->>0 and ht.source_id=h->>'source_ticket_id'
          and k.resolution=payload->'proposed_steps'->>0
          and lower(k.product)=lower(t.product) and lower(k.product_version)=lower(t.product_version)
          and lower(k.operating_system)=lower(t.operating_system)
          and (nullif(t.error_code,'') is null or upper(t.error_code)=any(k.error_codes))
       ) then raise invalid_parameter_value; end if;
   elsif nullif(payload->>'reply','') is not null or jsonb_array_length(payload->'proposed_steps')>0 then
     raise invalid_parameter_value;
   end if;
   insert into public.ai_suggestions(ticket_id,response,generation_revision,generated_by)
    values(target,payload,rev,auth.uid()) returning * into latest;
   insert into public.retrieval_results(suggestion_id,knowledge_id,rank,score,explanation)
    select latest.id,(h->>'id')::uuid,(h->>'rank')::int,(h->>'score')::float8,h
    from jsonb_array_elements(hits) h;
   insert into public.audit_events(actor_id,resource_id,action)
     values(auth.uid(),latest.id,'suggestion.'||(payload->>'status'));
   return jsonb_build_object('id',latest.id);
 end if;
 raise invalid_parameter_value;
end $$;
revoke all on function public.suggestion_job from public,anon,authenticated;
grant execute on function public.suggestion_job to authenticated;
notify pgrst,'reload schema';
commit;
