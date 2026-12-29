begin;
alter table public.tickets
 add reference bigint generated always as identity (start with 1001) unique,
 add resolved_at timestamptz, add closed_at timestamptz, add reopened_at timestamptz,
 add archived_at timestamptz;
create index tickets_inbox on public.tickets(assigned_agent_id,status,updated_at desc);
create index tickets_dashboard on public.tickets(customer_id,updated_at desc);

-- Only the assigned agent sees the complaint. The queue contains no free text.
create function public.ticket_queue() returns table(id uuid, reference bigint, priority text, created_at timestamptz)
language sql stable security definer set search_path='' as $$
 select id,reference,priority,created_at from public.tickets
 where solvanta_private.my_role()='agent' and assigned_agent_id is null and status='open'
 order by created_at,id
$$;

-- Invoker rights keep the existing ticket visibility policies in effect.
create function public.ticket_summary() returns jsonb language sql stable security invoker set search_path='' as $$
 select jsonb_build_object('total',count(*),'active',count(*) filter(where status not in ('resolved','closed')),
 'waiting',count(*) filter(where status='awaiting_customer'),
 'resolved',count(*) filter(where status in ('resolved','closed')))
 from public.tickets where archived_at is null or solvanta_private.my_role()='agent'
$$;

-- Single transaction per command. Never accept an actor or role from a caller.
create function public.ticket_command(op text, target uuid, data jsonb)
returns uuid language plpgsql security definer set search_path='' as $$
declare
 actor uuid := auth.uid();
 who text := solvanta_private.my_role();
 t public.tickets%rowtype;
 next_state text;
 note text := btrim(data->>'body');
begin
 if actor is null or who is null or who not in ('customer','agent') then
  raise insufficient_privilege;
 end if;
 if jsonb_typeof(data) is distinct from 'object' or octet_length(data::text)>131072 then
  raise exception 'Invalid request' using errcode='22023';
 end if;
 if op='create' and who='customer' then
  if coalesce(data->>'product','') !~ '[^[:space:]]' or length(data->>'product')>120
    or coalesce(data->>'subject','') !~ '[^[:space:]]' or coalesce(data->>'description','') !~ '[^[:space:]]'
    or length(data->>'product_version')>80 or length(data->>'operating_system')>120
    or length(data->>'error_code')>80 then raise exception 'Invalid ticket' using errcode='22023'; end if;
  insert into public.tickets(customer_id,subject,description,product,product_version,operating_system,error_code,priority,category)
  values(actor,btrim(data->>'subject'),btrim(data->>'description'),btrim(data->>'product'),
   data->>'product_version',data->>'operating_system',data->>'error_code','medium','Other') returning * into t;
  insert into public.ticket_messages(ticket_id,author_id,body) values(t.id,actor,t.description);
 else
  select * into t from public.tickets where id=target and (
    (who='customer' and customer_id=actor) or
    (who='agent' and (assigned_agent_id=actor or (assigned_agent_id is null and op='claim')))
  ) for update;
  if not found then raise no_data_found; end if;
  next_state := t.status;
  if op='claim' and who='agent' and t.status='open' and t.assigned_agent_id is null then
   t.assigned_agent_id := actor;
   next_state := 'in_progress';
  elsif op='reply' and t.status not in ('resolved','closed') and note ~ '[^[:space:]]' then
   insert into public.ticket_messages(ticket_id,author_id,body) values(t.id,actor,note);
   if who='customer' and t.status='awaiting_customer' then next_state:='in_progress'; end if;
  elsif op='edit' and who='agent' and t.status not in ('resolved','closed')
   and data->>'priority' in ('low','medium','high','critical')
   and data->>'category' in ('Authentication','Payment','Application crash','Network','Notifications','Performance','General inquiry','Security','Other') then
   t.priority:=data->>'priority'; t.category:=data->>'category';
  elsif op='status' and who='agent' and (
    (t.status='open' and data->>'status'='in_progress') or
    (t.status='in_progress' and data->>'status' in ('awaiting_customer','resolved')) or
    (t.status='awaiting_customer' and data->>'status' in ('in_progress','resolved')) or
    (t.status='resolved' and data->>'status'='closed')) then
   next_state:=data->>'status';
  elsif op='feedback' and who='customer' and t.status in ('awaiting_customer','resolved')
    and jsonb_typeof(data->'resolved')='boolean' then
   insert into public.resolution_feedback(ticket_id,author_id,resolved) values(t.id,actor,(data->>'resolved')::boolean);
   next_state:=case when (data->>'resolved')::boolean then 'resolved' else 'in_progress' end;
  elsif op='reopen' and t.status in ('resolved','closed') then
   next_state:='in_progress';
   if who='customer' then
    insert into public.resolution_feedback(ticket_id,author_id,resolved) values(t.id,actor,false);
   end if;
  elsif op='archive' and who='customer' and t.status='closed' and t.archived_at is null then
   t.archived_at:=now();
  else raise exception 'Unavailable action' using errcode='PT409';
  end if;
  if next_state='in_progress' and t.status in ('resolved','closed') then
   t.reopened_at:=now(); t.resolved_at:=null; t.closed_at:=null; t.archived_at:=null;
  end if;
  if next_state='resolved' and t.status<>'resolved' then t.resolved_at:=now(); end if;
  if next_state='closed' then t.closed_at:=now(); end if;
  update public.tickets set assigned_agent_id=t.assigned_agent_id,status=next_state,priority=t.priority,
   category=t.category,resolved_at=t.resolved_at,closed_at=t.closed_at,reopened_at=t.reopened_at,
   archived_at=t.archived_at where id=t.id;
 end if;
 insert into public.audit_events(actor_id,resource_id,action)
 values(actor,t.id,'ticket.'||op||case when op='status' then '.'||next_state else '' end);
 return t.id;
end $$;
revoke all on function public.ticket_queue(), public.ticket_summary(), public.ticket_command(text,uuid,jsonb) from public,anon;
grant execute on function public.ticket_queue(), public.ticket_summary(), public.ticket_command(text,uuid,jsonb) to authenticated;
notify pgrst, 'reload schema';
commit;
