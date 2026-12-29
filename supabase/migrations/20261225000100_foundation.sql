begin;
create schema solvanta_private;
revoke all on schema solvanta_private from public;
grant usage on schema solvanta_private to authenticated;

create table public.profiles (
 id uuid primary key references auth.users(id) on delete cascade,
 role text not null default 'customer' check(role in ('customer','agent','admin')),
 full_name text check(length(full_name)<=120)
);
create function solvanta_private.new_profile() returns trigger language plpgsql
security definer set search_path='' as $$
begin
 insert into public.profiles(id) values(new.id);
 return new;
end $$;
revoke all on function solvanta_private.new_profile() from public, anon, authenticated;
create trigger create_profile after insert on auth.users
 for each row execute function solvanta_private.new_profile();
insert into public.profiles(id) select id from auth.users;

create table public.tickets (
 id uuid primary key default gen_random_uuid(),
 customer_id uuid not null references public.profiles,
 assigned_agent_id uuid references public.profiles,
 subject text not null check(length(trim(subject)) between 1 and 200),
 description text not null check(length(trim(description)) between 1 and 20000),
 product text not null, product_version text, operating_system text, error_code text,
 category text, priority text check(priority in ('low','medium','high','critical')),
 status text not null default 'open' check(status in ('open','in_progress','awaiting_customer','resolved','closed'))
);
create index tickets_customer on public.tickets(customer_id);
create index tickets_agent on public.tickets(assigned_agent_id);
create table public.ticket_messages (
 id uuid primary key default gen_random_uuid(),
 ticket_id uuid not null references public.tickets,
 author_id uuid not null references public.profiles,
 body text not null check(length(trim(body)) between 1 and 20000)
);
create table public.historical_tickets (
 id uuid primary key default gen_random_uuid(), source_id text unique not null,
 content_hash text not null, resolved boolean not null, metadata jsonb not null default '{}',
 ingestion_status text not null default 'pending'
);
create table public.historical_ticket_messages (
 id uuid primary key default gen_random_uuid(),
 historical_ticket_id uuid not null references public.historical_tickets,
 sequence_no int not null, speaker text not null, body text not null,
 unique(historical_ticket_id,sequence_no)
);
create table public.knowledge_records (
 id uuid primary key default gen_random_uuid(),
 source_ticket_id uuid unique not null references public.historical_tickets,
 issue text not null, symptoms text, root_cause text, resolution text, verification text,
 product text, product_version text, operating_system text, error_codes text[] not null default '{}',
 category text, severity text, is_verified boolean not null default false,
 provenance jsonb not null default '{}', embedding_model text,
 check(not is_verified or (nullif(trim(resolution),'') is not null and nullif(trim(verification),'') is not null))
);
create table public.ai_suggestions (
 id uuid primary key default gen_random_uuid(), ticket_id uuid not null references public.tickets,
 response jsonb not null, decision text check(decision in ('auto_response','human_review','escalation')),
 review_status text not null default 'pending', reviewer_id uuid references public.profiles
);
create table public.retrieval_results (
 id uuid primary key default gen_random_uuid(), suggestion_id uuid not null references public.ai_suggestions,
 knowledge_id uuid not null references public.knowledge_records,
 rank int not null check(rank>0), score double precision not null, explanation jsonb not null,
 unique(suggestion_id,knowledge_id)
);
create table public.escalations (
 id uuid primary key default gen_random_uuid(), ticket_id uuid not null references public.tickets,
 reason text not null, queue text not null, handled_at timestamptz
);
create table public.resolution_feedback (
 id uuid primary key default gen_random_uuid(), ticket_id uuid not null references public.tickets,
 author_id uuid not null references public.profiles, resolved boolean not null, comment text
);
create table public.evaluation_runs (
 id uuid primary key default gen_random_uuid(), dataset_version text not null,
 method text not null, metrics jsonb, configuration jsonb not null
);
create table public.audit_events (
 id uuid primary key default gen_random_uuid(), actor_id uuid references public.profiles,
 action text not null, resource_id uuid
);

create function solvanta_private.touch() returns trigger language plpgsql set search_path='' as $$
begin new.updated_at=now(); return new; end $$;
do $$
declare t text;
begin
 foreach t in array array['profiles','tickets','ticket_messages','historical_tickets',
 'historical_ticket_messages','knowledge_records','ai_suggestions','retrieval_results',
 'escalations','resolution_feedback','evaluation_runs','audit_events'] loop
  execute format('alter table public.%I add created_at timestamptz not null default now(), add updated_at timestamptz not null default now()',t);
  execute format('create trigger touch before update on public.%I for each row execute function solvanta_private.touch()',t);
  execute format('alter table public.%I enable row level security',t);
  execute format('revoke all on public.%I from public, anon, authenticated',t);
 end loop;
 foreach t in array array['ticket_messages','ai_suggestions','escalations','resolution_feedback'] loop
  execute format('create index on public.%I(ticket_id,created_at)',t);
 end loop;
end $$;

-- Only the database owner can change roles during bootstrap.
create function solvanta_private.my_role() returns text language sql stable
security definer set search_path='' as $$
 select role from public.profiles where id=auth.uid()
$$;
revoke all on function solvanta_private.my_role() from public, anon;
grant execute on function solvanta_private.my_role() to authenticated;
grant select on public.profiles, public.tickets, public.ticket_messages to authenticated;
create policy profile_read on public.profiles for select to authenticated
 using(id=auth.uid() or solvanta_private.my_role()='admin');
create policy ticket_read on public.tickets for select to authenticated
 using((customer_id=auth.uid() and solvanta_private.my_role()='customer')
 or (assigned_agent_id=auth.uid() and solvanta_private.my_role()='agent'));
create policy message_read on public.ticket_messages for select to authenticated
 using(exists(select 1 from public.tickets t where t.id=ticket_id));
commit;
