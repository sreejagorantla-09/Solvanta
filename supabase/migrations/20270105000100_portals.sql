begin;
-- No direct profile writes or access to auth.users from the browser.
create function public.portal_admin(op text, term text default '', filter_role text default '',
 page_no int default 1, target uuid default null, previous_role text default null,
 desired_role text default null, expected timestamptz default null)
returns jsonb language plpgsql security definer set search_path='' as $$
declare person public.profiles; result jsonb;
begin
 if solvanta_private.my_role() is distinct from 'admin' then raise insufficient_privilege; end if;
 if op='overview' then
  return jsonb_build_object(
   'users',(select count(*) from public.profiles),
   'tickets',(select count(*) from public.tickets),
   'active',(select count(*) from public.tickets where status not in ('closed','resolved')),
   'escalated',(select count(distinct e.ticket_id) from public.escalations e join public.tickets t on t.id=e.ticket_id
     where handled_at is null and t.status not in ('resolved','closed')),
   'categories',(select coalesce(jsonb_object_agg(label,n),'{}') from
     (select coalesce(category,'Other') label,count(*) n from public.tickets group by 1) x),
   'historical',(select count(*) from public.historical_tickets),
   'extracted',(select count(*) from public.knowledge_records),
   'verified',(select count(*) from public.knowledge_records k join public.historical_tickets h
      on h.id=k.source_ticket_id where k.is_verified and h.source_verified),
   'embedded',(select count(*) from public.knowledge_embeddings e join public.knowledge_records k
     on k.id=e.knowledge_id join public.historical_tickets h on h.id=k.source_ticket_id where k.is_verified and h.source_verified),
   'runs',(select count(*) from public.evaluation_runs),
   'last_run',(select max(created_at) from public.evaluation_runs));
 elsif op='users' then
  if page_no is null or page_no not between 1 and 100000 or length(term)>120 then raise invalid_parameter_value; end if;
  select coalesce(jsonb_agg(x),'[]') into result from (
   select p.id,p.role,p.full_name,p.updated_at,u.email from public.profiles p join auth.users u on p.id=u.id
   where (filter_role='' or p.role=filter_role) and
    strpos(lower(concat_ws(' ',p.full_name,u.email,p.id)),lower(term))>0
   order by p.created_at desc,p.id limit 21 offset (page_no-1)*20) x;
  return result;
 elsif op='history' then
  select coalesce(jsonb_agg(x),'[]') into result from (
   select actor_id,resource_id,action,created_at from public.audit_events where action like 'role.%'
   order by created_at desc limit 30) x;
  return result;
 elsif op='change' then
  if target is null or target=auth.uid() or desired_role is null or desired_role not in ('customer','agent')
    then raise insufficient_privilege; end if;
  select * into person from public.profiles where id=target for update;
  if not found or person.role='admin' then raise insufficient_privilege; end if;
  if person.role=desired_role or previous_role is distinct from person.role or expected is distinct from person.updated_at
    or exists(select from public.tickets where (customer_id=target or assigned_agent_id=target)
      and status not in ('resolved','closed')) then raise sqlstate 'PT409'; end if;
  update public.profiles set role=desired_role where id=target;
  insert into public.audit_events(actor_id,resource_id,action)
    values(auth.uid(),target,'role.'||person.role||'.'||desired_role);
  return jsonb_build_object('id',target,'role',desired_role);
 end if;
 raise invalid_parameter_value;
end $$;
revoke all on function public.portal_admin from public,anon;
grant execute on function public.portal_admin to authenticated;
notify pgrst,'reload schema';
commit;
