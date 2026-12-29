begin;
set local search_path=pg_catalog,extensions,public;
-- Resolve the installed vector extension at creation, without a writable run-time search path.
create function solvanta_private.cosine(a vector,b vector)
returns double precision language sql immutable strict parallel safe
begin atomic
 select 1-(a <=> b);
end;
revoke all on function solvanta_private.cosine from public,anon,authenticated;

create index knowledge_search_terms on public.knowledge_records using gin
 (to_tsvector('english',issue||' '||coalesce(symptoms,''))) where is_verified;
create index knowledge_search_codes on public.knowledge_records using gin(error_codes) where is_verified;

create function public.retrieval_job(action text,version_tag text,engine text,
 model text default null,revision_tag text default null,query_text text default '',
 query_vector text default null,codes text[] default '{}',filters jsonb default '{}',
 ticket uuid default null)
returns jsonb language plpgsql security definer set search_path='' as $$
declare
 q tsquery;
 v public.knowledge_embeddings.embedding%type;
begin
 if coalesce(solvanta_private.my_role(),'') not in ('admin','agent') or not exists(
  select 1 from solvanta_private.privacy_worker where credential::text=
    (current_setting('request.headers',true)::jsonb->>'x-privacy-worker')
 ) then raise insufficient_privilege; end if;
 if action='evidence' then
  return (select t.messages from solvanta_private.threads(version_tag) t join public.knowledge_records k
   on k.source_ticket_id=t.id and k.revision=t.revision and k.extractor=engine
   where t.id=ticket and k.is_verified and t.source_verified and t.source_status='resolved');
 end if;
 if action<>'search' or length(query_text)>4000 or cardinality(codes)>20 then raise invalid_parameter_value; end if;
 v:=query_vector;
 -- Match any English content term. Quoted lexemes prevent user-supplied query operators.
 select string_agg(quote_literal(term),' | ')::tsquery into q
  from unnest(tsvector_to_array(to_tsvector('english',query_text))) term;
 return (
  with eligible as materialized (
   select i.knowledge_id,i.input_hash,i.source_revision from solvanta_private.embedding_inputs(version_tag,engine) i
   join public.knowledge_records k on k.id=i.knowledge_id
   where not exists(select from jsonb_each_text(filters) f
     where case when f.key='error_code' then not (f.value=any(k.error_codes))
     else lower(to_jsonb(k)->>f.key) is distinct from lower(f.value) end)
  ), sem as (
   select e.knowledge_id,solvanta_private.cosine(e.embedding,v) similarity
   from eligible i join public.knowledge_embeddings e using(knowledge_id)
   where v is not null and e.source_revision=i.source_revision and e.input_hash=i.input_hash
     and e.model_name=model and e.model_revision=revision_tag
   order by similarity desc,e.knowledge_id limit 100
  ), kw as (
   select k.id knowledge_id,ts_rank_cd(to_tsvector('english',k.issue||' '||coalesce(k.symptoms,'')),q) relevance
   from eligible i join public.knowledge_records k on k.id=i.knowledge_id
   where q is not null and k.is_verified and to_tsvector('english',k.issue||' '||coalesce(k.symptoms,'')) @@ q
   order by relevance desc,k.id limit 100
  ), exact_hits as (
   select k.id knowledge_id from public.knowledge_records k join eligible i on k.id=i.knowledge_id
   where k.is_verified and k.error_codes && codes
  ), matches as (
   select knowledge_id from sem union select knowledge_id from kw union select knowledge_id from exact_hits
  )
  select jsonb_build_object('eligible',(select count(*) from eligible),
    'semantic_ready',exists(select from sem),
    'rows',coalesce(jsonb_agg(jsonb_build_object(
     'id',k.id,'ticket',k.source_ticket_id,'source_ticket_id',h.source_id,
     'issue',k.issue,'symptoms',k.symptoms,'root_cause',k.root_cause,'hypothesis',k.hypothesis,
     'resolution',k.resolution,'verification',k.verification,'product',k.product,
     'product_version',k.product_version,'operating_system',k.operating_system,'category',k.category,
     'severity',k.severity,'error_codes',k.error_codes,'is_verified',k.is_verified,
     'semantic',s.similarity,'keyword',w.relevance,'exact',x.knowledge_id is not null
    )),'[]'))
   from matches m join public.knowledge_records k on k.id=m.knowledge_id
   join public.historical_tickets h on h.id=k.source_ticket_id
   left join sem s on s.knowledge_id=m.knowledge_id
   left join kw w on w.knowledge_id=m.knowledge_id
   left join exact_hits x on x.knowledge_id=m.knowledge_id
 );
end $$;
revoke all on function public.retrieval_job from public,anon,authenticated;
grant execute on function public.retrieval_job to authenticated;
commit;
