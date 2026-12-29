begin;
alter table public.evaluation_runs add column if not exists report_hash text;
create unique index if not exists evaluation_runs_report_hash_key
 on public.evaluation_runs(report_hash);
create or replace function public.evaluation_admin(op text, report jsonb default null, run_id uuid default null)
returns jsonb language plpgsql security definer set search_path='' as $$
declare result jsonb; key_hash text; rid uuid;
begin
 if solvanta_private.my_role() is distinct from 'admin' then raise insufficient_privilege; end if;
 if op='analytics' then
  select jsonb_build_object(
   'total',count(*),'open',count(*) filter(where status='open'),
   'resolved',count(*) filter(where status in ('resolved','closed')),
   'escalated',count(*) filter(where status not in ('resolved','closed') and exists(
     select from public.escalations e where e.ticket_id=t.id and e.handled_at is null)),
   'hours',avg(extract(epoch from resolved_at-created_at)/3600) filter(where status in ('resolved','closed')),
   'reopened',count(*) filter(where reopened_at is not null),
   'ever_resolved',count(*) filter(where resolved_at is not null or reopened_at is not null or status in ('resolved','closed')),
   'categories',(select coalesce(jsonb_object_agg(label,n),'{}') from
      (select coalesce(category,'Other') label,count(*) n from public.tickets group by 1) c),
   'priorities',(select coalesce(jsonb_object_agg(label,n),'{}') from
      (select coalesce(priority,'Unknown') label,count(*) n from public.tickets group by 1) p),
   'trend',(select jsonb_agg(jsonb_build_object('day',d::date,'tickets',n) order by d) from (
      select d,count(tk.id) n from generate_series((now() at time zone 'UTC')::date-29,
        (now() at time zone 'UTC')::date,interval '1 day') d
       left join public.tickets tk on (tk.created_at at time zone 'UTC')::date=d::date group by d) z)
  ) into result from public.tickets t;
  return result || (select jsonb_build_object(
    'decisions',count(decision),'review',count(*) filter(where decision='human_review'),
    'accepted',count(*) filter(where review_status in ('approve','edit')),
    'reviewed',count(*) filter(where review_status in ('approve','edit','reject'))
   ) from public.ai_suggestions) || (select jsonb_build_object(
     'auto',count(*),'confirmed',count(*) filter(where exists(
       select from public.resolution_feedback f where f.resolution_id=e.id and f.resolved)))
     from public.resolution_events e where kind='auto');
 elsif op='save' then
  if report->>'version' is distinct from 'benchmark-1' or length(report::text)>1500000
    or jsonb_array_length(report->'cases') is distinct from 100
    or jsonb_array_length(report->'calibration') is distinct from 20
    or not (report ?& array['configuration','quality','fingerprint','measured_at','retrieval','thresholds'])
    then raise invalid_parameter_value; end if;
  key_hash:=encode(sha256(convert_to(report::text,'UTF8')),'hex');
  insert into public.evaluation_runs(dataset_version,method,configuration,metrics,report_hash)
    values(report->>'version','comparison',report->'configuration',report,key_hash)
    on conflict(report_hash) do nothing returning id into rid;
  if rid is null then select id into rid from public.evaluation_runs where report_hash=key_hash;
  else insert into public.audit_events(actor_id,resource_id,action) values(auth.uid(),rid,'evaluation.import'); end if;
  return jsonb_build_object('id',rid);
 elsif op='history' then
  return (select coalesce(jsonb_agg(x),'[]') from (
    select id,created_at,metrics->>'measured_at' measured_at,dataset_version from public.evaluation_runs
    where report_hash is not null order by created_at desc limit 50) x);
 elsif op='load' then
  return (select metrics from public.evaluation_runs where id=run_id and report_hash is not null);
 end if;
 raise invalid_parameter_value;
end $$;
revoke all on function public.evaluation_admin from public,anon;
grant execute on function public.evaluation_admin to authenticated;
notify pgrst,'reload schema';
commit;
