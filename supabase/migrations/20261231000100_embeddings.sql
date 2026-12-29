begin;
create schema if not exists extensions;
create extension if not exists vector with schema extensions;
-- Bind vector types at creation, including installations already in public.
set local search_path=pg_catalog,extensions,public;

create table public.knowledge_embeddings (
 knowledge_id uuid primary key references public.knowledge_records on delete cascade,
 model_name text not null, model_revision text not null, dimensions int not null default 384 check(dimensions=384),
 source_revision text not null, input_hash text not null,
 embedding vector(384) not null check(vector_norm(embedding) between 0.999 and 1.001),
 generated_at timestamptz not null default now()
);
create table public.embedding_runs (
 id uuid primary key default gen_random_uuid(), actor_id uuid not null references public.profiles,
 model_name text not null, model_revision text not null, saved integer not null default 0,
 failed integer not null default 0, created_at timestamptz not null default now()
);
create index embedding_recent on public.embedding_runs(created_at desc);
alter table public.knowledge_embeddings enable row level security;
alter table public.embedding_runs enable row level security;
revoke all on public.knowledge_embeddings, public.embedding_runs from public,anon,authenticated;

-- Read only the current sanitized knowledge projection. No replies, solution or raw metadata.
create function solvanta_private.embedding_inputs(policy text,engine text)
returns table(knowledge_id uuid, source_revision text, input_text text, input_hash text)
language sql stable set search_path='' as $$
 select id,revision,body,encode(sha256(convert_to(body,'UTF8')),'hex') from (
  select k.id,k.revision,concat_ws(E'\n',
    'Issue: '||k.issue,'Symptoms: '||k.symptoms,'Product: '||k.product,
    'Version: '||k.product_version,'System: '||k.operating_system,
    'Category: '||k.category,'Error codes: '||nullif(array_to_string(k.error_codes,', '),'')) body
  from solvanta_private.threads(policy) t join public.knowledge_records k
   on k.source_ticket_id=t.id and k.revision=t.revision and k.extractor=engine
  where k.is_verified and t.source_verified and t.source_status='resolved'
 ) inputs
$$;
revoke all on function solvanta_private.embedding_inputs from public,anon,authenticated;

create function public.embedding_job(action text,version_tag text,engine text,model text,revision_tag text,
 batch jsonb default null, failures integer default 0)
returns jsonb language plpgsql security definer set search_path='' as $$
declare n int;
begin
 if solvanta_private.my_role() is distinct from 'admin' or not exists(
   select 1 from solvanta_private.privacy_worker where credential::text=
    (current_setting('request.headers',true)::jsonb->>'x-privacy-worker')
 ) then raise insufficient_privilege; end if;
 if action='summary' or action='next' then
  return (with candidates as materialized (
    select i.*,e.knowledge_id is not null as done
    from solvanta_private.embedding_inputs(version_tag,engine) i
    left join public.knowledge_embeddings e on e.knowledge_id=i.knowledge_id
     and e.source_revision=i.source_revision and e.input_hash=i.input_hash
     and e.model_name=model and e.model_revision=revision_tag
  ) select case when action='next' then
    (select coalesce(jsonb_agg(x),'[]') from
      (select * from candidates where not done order by knowledge_id limit 16) x)
    else jsonb_build_object('eligible',count(*),'embedded',count(*) filter(where done),
      'pending',count(*) filter(where not done),
      'historical',(select count(*) from public.historical_tickets),
      'bytes',(select coalesce(sum(pg_column_size(e.embedding)),0) from public.knowledge_embeddings e
       join candidates c using(knowledge_id) where c.done)) end from candidates);
 elsif action='runs' then
  return (select coalesce(jsonb_agg(x),'[]') from (
    select id,created_at,saved,failed,model_name,model_revision from public.embedding_runs
    order by created_at desc limit 20) x);
 elsif action='failure' and failures between 1 and 16 then
  insert into public.embedding_runs(actor_id,model_name,model_revision,failed)
   values(auth.uid(),model,revision_tag,failures);
  return to_jsonb(failures);
 elsif action='save' and jsonb_array_length(batch) between 1 and 16 then
  -- Convert via the bound column type, independent of the extension schema.
  insert into public.knowledge_embeddings as e(knowledge_id,model_name,model_revision,
    source_revision,input_hash,embedding)
  select i.knowledge_id,model,revision_tag,i.source_revision,i.input_hash,b.embedding
   from jsonb_populate_recordset(null::public.knowledge_embeddings,batch) b
   join solvanta_private.embedding_inputs(version_tag,engine) i
    on i.knowledge_id=b.knowledge_id and i.input_hash=b.input_hash and i.source_revision=b.source_revision
  on conflict(knowledge_id) do update set
    (model_name,model_revision,source_revision,input_hash,embedding,generated_at)=
    (excluded.model_name,excluded.model_revision,excluded.source_revision,excluded.input_hash,excluded.embedding,now())
    where (e.model_name,e.model_revision,e.source_revision,e.input_hash) is distinct from
    (excluded.model_name,excluded.model_revision,excluded.source_revision,excluded.input_hash);
  get diagnostics n=row_count;
  insert into public.embedding_runs(actor_id,model_name,model_revision,saved)
    values(auth.uid(),model,revision_tag,n);
  return to_jsonb(n);
 end if;
 raise invalid_parameter_value;
end $$;
revoke all on function public.embedding_job from public,anon,authenticated;
grant execute on function public.embedding_job to authenticated;
commit;
