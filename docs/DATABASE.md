# Phase 2 · Hosted database setup

Use a new empty hosted Supabase project. This migration creates tables in public and adds a trigger on auth.users. Do not run it against an unrelated project. The local test creates its own temporary database.

1. In the Supabase dashboard, open SQL Editor. Paste the entire contents of supabase/migrations/20261225000100_foundation.sql and run once as the project owner. The transaction rolls back on failure. If objects already exist, inspect the project before trying again. This manual setup does not create CLI migration history.
2. In Authentication URL Configuration set the local Site URL to http://localhost:5173 and allow http://localhost:5173/login as a redirect. Keep email confirmation enabled. Set the password minimum to at least eight characters in the provider settings.
3. Copy .env.example to frontend/.env.local if missing. Fill VITE_SUPABASE_URL with the HTTPS project URL and VITE_SUPABASE_PUBLISHABLE_KEY with the sb_publishable_ value from the project Connect dialog or API Keys. Use plain unquoted values with no spaces. These are public settings. Never store a secret key, password or service role key there.
4. Restart both servers using README Phase 2 instructions. Register at /register, confirm by email, sign in at /login and expect Verified role · customer. Sign out, try an incorrect password, then sign back in. Try /api/v1/auth/me without a token and expect 401. Verify that /api/v1/admin/access denies a customer with 403 using a signed-in test client. Do not paste access tokens into chat or logs.
5. For a dedicated test agent or first admin, verify the confirmed user UUID in Authentication > Users. Only the project owner should run an update such as `update public.profiles set role='agent' where id='REPLACE_WITH_VERIFIED_UUID' and role='customer' returning id,role;` in SQL Editor. For the first admin use admin instead of agent. Verify exactly one row changed. Refresh the account page. Ordinary users cannot run role updates.
6. Hosted verification is pending. Repeat cross-user checks with two test customers and an assigned test agent before using any real data. Never use privileged keys for these checks.

## Schema guide

All tables have a unique UUID primary key id, created_at and automatically maintained updated_at. A foreign key links to an existing row. PostgreSQL indexes primary and unique keys automatically. Authenticated users have no direct writes in this phase. Unlisted permissions are denied, including anonymous reads. Later phases will add specific operations and policies.

| Table | Purpose and columns | Indexes and access |
|---|---|---|
| profiles | id links to auth.users, role controls permissions, full_name is optional. Signup trigger ignores user role claims. | Own row or admin. |
| tickets | customer_id and assigned_agent_id link profiles. subject, description, product, product_version, operating_system and error_code describe the issue. category and priority route work. status tracks progress. | Customer and agent indexes support owner and assigned agent reads. |
| ticket_messages | ticket_id links the conversation, author_id links the speaker profile, body holds private text. | Ticket and creation time index. Reads follow ticket visibility. |
| historical_tickets | source_id uniquely identifies an import, content_hash detects changes, resolved marks outcome, metadata holds source details, ingestion_status tracks processing. | Unique source index. Restricted import data. |
| historical_ticket_messages | historical_ticket_id links the import. sequence_no orders speaker and body. | Unique ticket and sequence. Restricted raw messages. |
| knowledge_records | source_ticket_id links one historical thread. issue, symptoms, root_cause, resolution and verification preserve evidence. product, product_version, operating_system, error_codes, category and severity support search. is_verified gates reuse. provenance maps evidence to messages. embedding_model reserves model identity. | Unique source. Restricted until sanitized access rules. Vector dimension and index deferred to Phase 7. |
| ai_suggestions | ticket_id links a draft response. decision records routing, review_status tracks approval and reviewer_id links a profile. | Ticket and time. Restricted pending review workflow. |
| retrieval_results | suggestion_id and knowledge_id link a draft to evidence. rank, score and explanation record why it matched. | Unique suggestion and evidence pair. Restricted internal evidence. |
| escalations | ticket_id, reason, destination queue and handled_at track handoff. | Ticket and time. Restricted pending workflow. |
| resolution_feedback | ticket_id and author_id link an outcome to a ticket and profile. resolved and comment capture feedback. | Ticket and time. Restricted pending workflow. |
| evaluation_runs | dataset_version, method and configuration identify an experiment. metrics stores results. | Primary key only. Restricted pending evaluation dashboard. |
| audit_events | actor_id links a profile. action describes the operation and resource_id identifies its target. | Primary key only. Restricted internal history. |

The private role lookup reads only the caller's role to avoid a profile policy calling itself. Ticket ownership is checked inside PostgreSQL. Status values are constrained here. Phase 3 will enforce transitions.

## Phase 3 migration

Apply 20261227000100_ticket_management.sql once after the foundation. The unique reference starts at 1001 for display as SOL-1001. Internal relationships still use UUIDs. resolved_at and closed_at track the current resolution cycle. Reopening clears those fields and archived_at, and records reopened_at. Customer and agent indexes support ordered inbox reads.

ticket_command locks an existing row while checking ownership and status. Its elevated privileges are restricted to explicitly coded actions. Direct table writes stay denied. The actor comes from auth.uid(). Only agents may claim an unassigned open ticket. The queue shows UUID, reference, priority and creation time. Only the owner or assigned agent can read the thread. All agents are trusted to claim work in this single support queue. Admin does not imply agent access.

Creation stores the description and an opening message. Replies use ticket_messages. Audit entries store action, actor and resource ID without message text. Feedback stores each submitted outcome. Agent verification is manual. New tickets default to medium priority and Other until manual classification. Ticket content remains private but unsanitized until Phase 5.

## Phase 4 · Historical imports

Create and confirm a dedicated third test account before using this query. Replace both placeholders with the same new user's details. Run once as project owner. Verify one admin result. If no row changes, check the identity and confirmation status before continuing. Do not remove the filters.

```sql
update public.profiles p set role='admin'
from auth.users u
where p.id=u.id and p.id='REPLACE_WITH_NEW_UUID'::uuid
  and lower(u.email)=lower('REPLACE_WITH_NEW_EMAIL')
  and u.email_confirmed_at is not null and p.role='customer'
  and not exists (select 1 from public.tickets t where t.customer_id=p.id or t.assigned_agent_id=p.id)
returning p.id,p.role;
```

The migration adds source_status and source_verified to historical_tickets. The resolved flag includes resolved cases without confirmation. The separate source flag describes the importer's claim. sent_at records original message time independently of created_at. Raw tables retain restricted access.

ingestion_runs has UUID primary key id, actor_id referencing profiles, format, total, inserted, updated, skipped, rejected and created_at/completed_at. A descending creation index supports history. ingestion_errors uses (run_id, position) as its primary key, with run_id referencing ingestion_runs. It stores a safe reason and creation time. These are immutable reports for committed batches. Syntax failures and rolled-back transactions do not create history. Filenames and raw exceptions are omitted to reduce sensitive data exposure.

Authenticated administrators may read reports through RLS. Only the guarded import_history function writes imported data. It locks historical imports for the duration of one batch. ingestion_summary returns counts only after checking admin role. No browser credentials can modify roles. Database owners and server secrets remain privileged.

## Phase 5 · Privacy storage

Apply the Phase 5 migration once. The private worker credential is explained in PRIVACY.md. Three new application tables have RLS enabled and no direct browser grants. A security-definer function with an empty search path checks the caller and the separate worker header. Private views assemble source text and current progress.

- sanitization_runs uses UUID id as primary key. actor_id references profiles. scope separates live and historical data. policy_version tracks the rules. started_at has a recent-run index. completed_at records completion. Counts derive from work events.
- sanitized_records uses UUID id and exactly one foreign key to a ticket or message in the live or historical tables. Deleting a replaced source cascades to its derived copy. Generated kind and source_id form a unique index. source_fingerprint and policy_version detect stale data. Only passed rows may have sanitized_text. entity_counts contains aggregate counts. created_at and updated_at describe processing times.
- sanitization_events uses run_id, kind and source_id as the primary key. run_id references the run. record_id points to the derived output, or becomes null if replaced. source_fingerprint tracks the snapshot. outcome records pending, skipped, passed, quarantined or failed. reason_code and entity_counts hold safe diagnostics. created_at records enqueue time. Indexes support pending lookups and record references.
- solvanta_private.privacy_worker is a private singleton credential table. It has a boolean primary key and a randomly generated credential restricted to database owners. Never publish this value or expose the private schema.
