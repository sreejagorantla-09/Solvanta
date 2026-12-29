# Solvanta architecture

For the complete system see [data flow and API guide](RELEASE.md#how-the-application-fits-together). The sections below describe the original components as they were introduced.

## Phase 1 health check

One frontend and one modular Python backend run locally.

```text
React App → checkHealth → GET /api/v1/health → FastAPI router
React status ← validated JSON ← HealthResponse ← health()
```

The browser sends a request on page load and on each manual check. The displayed status reflects the last check. FastAPI's CORS middleware allows the development page at http://localhost:5173 to read the response. CORS controls browser access and does not authenticate users.

The route checks that the API can respond. It makes no database or model requests. Future business logic and storage access will live outside route handlers.

## Phase 2

Browser → Supabase Auth → bearer access token → FastAPI → Supabase Auth user endpoint → PostgreSQL profile through PostgREST with the same token → verified role.

The public project key identifies the application. The access token identifies the caller. Browser sign-out removes the local session. Previously issued access tokens can remain valid until expiry. The API accepts no role supplied by the browser. Admin access is tested through a read-only endpoint.

## Phase 3 · Ticket operations

Desk.tsx handles customer lists, counts, new submissions and the agent queue. Thread.tsx displays conversation pages and permitted actions. services/tickets.ts sends the current session token to FastAPI. Navigation uses plain links with URL query parameters. Refresh for updates from other users.

Browser → /api/v1/tickets → authenticated Desk service → Tickets repository → Supabase REST with caller token → RLS reads or transactional ticket_command → ticket UUID → reload detail.

GET tickets lists visible cases, GET summary returns real counts, GET queue exposes unclaimed references to agents. POST tickets creates a case. GET an individual UUID reads details. GET and POST messages read or append replies. PATCH assignment claims an open case for the current agent, PATCH on the UUID updates category and priority, PATCH status applies agent transitions. POST feedback and reopen handle customer outcomes and renewed work. DELETE archives a closed ticket for its owner. No permanent deletion or arbitrary reassignment.

Default page size is 20, maximum 100. Conversation page one contains the latest replies in chronological order. Active includes open, in progress and awaiting customer. Waiting is a subset of active. Resolved or closed counts both states. Customer totals exclude archived tickets. Agent totals cover assigned tickets only.

## Phase 4 · Ingestion

Imports.tsx → ingestion.ts → FastAPI admin dependency → bounded file stream → parsers → Historical validation → preview or Imports.save → PostgreSQL import_history → counts and audit entry.

Routes under /api/v1/admin/ingestion accept POST /validate and /import with the raw JSON or CSV file as the body (application/json or text/csv). GET /summary provides counts. GET /runs lists batches. GET /runs/{id} fetches one batch and /runs/{id}/errors lists safe failures. List endpoints use page and limit. The UI validates before saving. Import repeats validation independently. No multipart library or background service is required.

## Phase 5 · Privacy

PrivacyCenter.tsx calls /api/v1/admin/privacy with the signed-in admin session. FastAPI verifies the role before reading preview input. POST /preview accepts plain text. POST /runs?scope=historical or live snapshots work. POST /runs/{job}/process handles the next bounded chunk in a thread pool. GET /runs, /runs/{job}, /summary, /quarantine and /samples support review. Lists use pages of 20.

The server-only worker header and admin identity are both required for database processing. Messages stay on the backend during analysis. The client receives progress and can explicitly request passed samples. The originals remain in the existing protected tables.

## Phase 9 · Ticket triage

See [Live triage](TRIAGE.md) for the classification rules, local model, assignment checks, escalation records and review flow.
