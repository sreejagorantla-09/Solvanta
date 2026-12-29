# Learning journal

## Phase 1 · A round trip from the browser

Imagine ringing a doorbell. Seeing the button tells you the frontend loaded. Hearing someone answer tells you the backend responded.

1. frontend/index.html provides a place for the interface. src/main.tsx starts React and loads index.css.
2. src/App.tsx runs refresh() on page load or a button click. It shows a waiting state while the request travels.
3. src/services/api.ts sends a GET request with fetch. GET asks to read something. The request times out after five seconds.
4. backend/app/main.py connects the FastAPI application to a group of addresses called a router. core/config.py identifies the browser origin allowed to read responses.
5. api/health.py defines health(). Pydantic checks its result against HealthResponse. FastAPI sends JSON, a text format for named values.
6. checkHealth() checks the HTTP result and the JSON shape. React updates the page with the returned message or shows a connection failure. The last check time comes from the browser.

### Setup lessons

Windows found a Store shortcut instead of a Python interpreter. Running python --version outside the restricted shell confirmed this. Installing Python 3.12.10 and using the explicit interpreter path avoids depending on shortcut order.

The restricted shell could not resolve the npm registry or write Git metadata. Retrying with the appropriate permissions succeeded. Check access before changing a project's configuration.

The first tests passed with a warning that Starlette was retiring support for the installed HTTPX client in its test helper. tests/test_health.py now uses HTTPX's own ASGI transport to send requests directly to the Python app. Warnings are treated as errors in the test command so changes like this are visible.

### Verification

Four API tests passed, including browser origin handling and rejection of POST. TypeScript and the build passed. tests/browser_check.py started the two servers independently and opened fresh Edge pages. Offline, online, offline and online all matched expectations. The health endpoint and API documentation returned HTTP 200, meaning success.

### Questions for you

1. Which program draws the button and which one answers the request?
2. Why can the button still appear when FastAPI is stopped?
3. What does HTTP 200 on the health endpoint prove?

Your answers are pending.

### Exercise

Follow the README to start both servers. Stop only FastAPI. Before clicking Check connection, predict what will happen. Click, record the result, restart FastAPI and try again. What stayed on the screen throughout?

## Phase 2 · Identity and access

Think of authentication as checking an ID card and authorization as checking which rooms the card opens. Row-Level Security checks each database row even if someone bypasses the interface.

Account.tsx submits credentials via services/supabase.ts and listens for session changes. api/auth.py exposes me and admin_access. services/auth.py verifies the caller using current_profile and enforces require_admin. core/security.py builds the HTTP client. repositories/profiles.py reads the matching profile. schemas/profile.py checks its shape. The migration creates profiles on signup and protects roles.

Local checks passed for authentication with simulated provider responses, the migration, four user identities, anonymous denial and the frontend build. Hosted verification pending.

Saved for final review
1. Why is a role typed into a registration form unsafe to trust?
2. What is the difference between HTTP 401 and 403?
3. Why must a message inherit the visibility of its ticket?

Exercise for later — compare two test customer profiles in separate browser sessions. Predict which rows each account can read before checking. Answers deferred by request.

## Phase 3 · The ticket journey

A ticket is a case folder. Messages are dated pages inside it. A transaction saves the folder, first page and audit entry together. A row lock lets only one agent claim the same case at a time. A state machine limits what can happen next.

NewTicket collects the form. The request helper attaches the signed-in session. backend/app/schemas/tickets.py checks input. api/tickets.py receives requests. services/tickets.py checks roles and agent transitions. repositories/tickets.py calls PostgreSQL through the Supabase API. ticket_command repeats permission checks inside the database, including when the browser bypasses FastAPI.

The hosted API initially returned PGRST202 because it could not locate ticket_summary. After the Phase 3 migration was applied, the dashboard worked. Local migrations do not update hosted Supabase.

The learner took SOL-1001 through Open → In Progress → Awaiting Customer → Resolved → Closed → In Progress. A display bug left Confirm resolution visible after resolution. We restricted that button to Awaiting Customer. The reopened case is active again and should stay out of verified solution retrieval.

Saved for final review
1. Why should the server derive customer_id from the logged-in identity?
2. Why do we save a ticket and its first message in the same transaction?
3. How does reopening differ from creating another ticket?

Exercise — follow the README walkthrough and compare dashboard totals before archiving and after reopening. Record which actions each account could perform.

## Phase 4 · Importing support history

A librarian checks each book against the catalog before shelving it. source_ticket_id acts as the catalog number and content_hash acts as the fingerprint. Repeating an import keeps ticket and message counts unchanged. This property is called idempotency. Each attempt that commits still receives a new report.

generate_synthetic_data.py creates the examples. parse_csv groups rows, Historical.thread checks ordering and prepare builds a safe preview. read_upload limits bytes. Imports.save sends the batch to import_history. The administrator sees counts and record positions rather than raw customer messages.

The hosted API initially returned PGRST202 because ingestion_summary was unavailable. Local PGlite success does not install hosted functions. Apply the Phase 4 migration once and verify the hosted admin screen.

Saved for final review
1. Why can the second import add a report without adding tickets?
2. Why might a resolved ticket be unsuitable as evidence?
3. Why store original message time separately from import time?

Exercise — import JSON then CSV, compare the two reports, and inspect the three deliberately rejected records. Predict the effect of editing one message before testing on a copy.
Hosted Phase 4 results confirmed. A successful CSV write was followed by an identity check failure during refresh. The dashboard now retries temporary 503 errors on import reads once and hides stale totals if refreshing fails. Refresh history before resubmitting any upload.
The invalid-file preview rejected all three examples as expected. A skipped ticket is valid but unchanged. A rejected ticket failed validation. Previewing either outcome does not write records.

## Phase 5 · Privacy

Think of preparing a photocopy for a colleague. Cover personal details on the copy while keeping the error code readable. Keep the original in restricted storage.

recognizers.py identifies patterns. pipeline.detect merges overlapping spans. clean uses Presidio to replace them. sanitize blocks unsafe results. The API checks admin roles. PrivacyStore uses a separate server-only worker credential. PrivacyCenter.tsx drives batches and resumes from the database.

The English model mistook a ticket reference and a filename for people. Comparing predicted positions with labeled positions exposed the mistake. Narrow exceptions now apply only to name predictions. The challenge suite found a lowercase name and an obfuscated email that the first rules missed. Both are covered by regression tests. Exact matches on those tests do not guarantee privacy for new messages.

Questions saved for the final review
1. How does a false positive affect retrieval?
2. Why must a missing model block AI processing?
3. What changes make a previously sanitized record stale?

Exercise for later — preview a fictional email alongside ERR_504. Put ERR_504 in a password assignment and compare. Repeat an unchanged historical run and inspect skips.

Hosted demo observation — The preview masked a fictional name and email while preserving ERR_504 and Android 14. A live sample also masked the team signature. Passing automated checks still calls for sample review.

## Phase 6 · Thread-aware knowledge extraction

1. Why could splitting a conversation at a fixed length lead to recommending a failed fix?
2. What evidence distinguishes an agent hypothesis from a confirmed cause?
3. Why should one quarantined message block the whole thread?

Exercise for later — open a verified and an unverified record in Knowledge Center. Trace the advice and final customer response to individual messages. Repeat extraction and explain why zero new records should be saved.

## Phase 7 · Embeddings

1. Why do a query and a historical problem need compatible models?
2. Why can a high cosine similarity still lead to the wrong fix?
3. Which changes should invalidate a stored vector?

Exercise for later — compare the fictional examples. Explain the scores, then rerun generation without changing any inputs and inspect the saved count.

## Phase 8 · Retrieval Lab

1. Why can ERR_504 match several unrelated problems?
2. Why combine ranks instead of adding cosine and text scores directly?
3. Why can returning no result be useful?

Exercise for later — search for ERR_504, then describe a crash on ConnectHub 2.4 on Android 14. Compare the ranking explanations. Change the product to TaskFlow and explain the difference.

## Phase 9 · Triage

1. Why might the priority of a duplicate charge differ from its technical severity?
2. Which part of the system can apply a proposed ticket change?
3. What should happen if a privacy check blocks a message?

Exercise for later — compare a routine fictional billing question with an unauthorized transaction. Review the queue, flags and model vote. Explain why one case bypassed the model.

## Phase 10 · Grounded replies

1. Why can two products with ERR_504 need different fixes?
2. Why check both the historical agent instruction and the customer confirmation?
3. When should an existing draft become unavailable?

Exercise for later — compare the TaskFlow and ConnectHub crash cases in [the walkthrough](GENERATION.md). Explain the evidence behind each outcome.

## Phase 11 · Review and feedback

1. Why does SOL-1003 require human review even with a high score?
2. How does the database prevent a second approval from sending another reply?
3. Why withdraw a previously confirmed case when the customer reopens it?

Exercise for later — inspect the points for a synthetic ticket. Compare its route with an incompatible product, then trace how a negative outcome changes the ticket. Keep automatic delivery disabled.

## Phase 12 · Portals

1. What does the server check when someone opens the admin user directory?
2. Why compare the timestamp again before saving a role change?
3. Why might the stored embedding count differ from the active model count?

Exercise for later — find SOL-1003 by reference, then by subject. Compare navigation for an agent and a customer. Explain which ticket permissions come from the database.

## Phase 13 · Analytics and evaluation

1. Why can precision at five be low when the correct result usually ranks first?
2. What workload does perfect escalation recall hide here?
3. How does a simulated automatic reply differ from a confirmed automatic resolution?

Exercise for later — inspect Q079 and Q080 in the report. Propose an abstention rule and describe how to test it on fresh examples.

## Phase 14 · Demonstrating the system

1. Why should you check the ticket URL as a second customer even when the list looks correct?
2. What could still fail when the health check returns OK?
3. Why do the results from seven drafts leave uncertainty about automatic delivery?

Exercise — follow the [demo](PHASE14.md#hosted-demonstration-and-results) on synthetic records. Explain the journey from submission through privacy checks, retrieval, review and customer feedback in your own words. Record one limitation and how you would retest it.

## Phase 15 · Desktop experience

1. Why should customer shortcuts stay hidden while the profile loads?
2. How would you test the admin status route independently of the sidebar?

Exercise — open and cancel the close dialog on a resolved test ticket. Check that the status stays resolved and keyboard focus returns to the trigger.

## Phase 16 · Demonstrating evidence

1. Why does 93.33% Recall@5 tell us little about actual resolution rates?
2. Which fields might be missing from a real complaint, and how could you measure their impact?

Exercise — rehearse the [five-minute demo](DEMO_SCRIPT.md). Explain one retrieval miss and defend one design decision using the [interview guide](INTERVIEW_PREPARATION.md).

## Phase 17 · Triage and clarification

1. Why might a ticket classified as Other still be routed to a security specialist?
2. Why does reducing escalations tell us little about resolution time?
3. What could change if more tickets lacked product versions?

Exercise — compare one case that moved to agent review and one that stayed with a specialist in the [two reports](PHASE17.md). Explain why neither should receive an automatic answer.

## Phase 18 · Local review

1. Why must the API verify permissions even when React hides every admin link?
2. Why can parallel dashboard reads improve waiting time without reducing query count?

Exercise — follow the missing identity and wrong profile tests in [test_auth.py](../backend/tests/test_auth.py). Explain why one returns 503 and the other returns 403.
