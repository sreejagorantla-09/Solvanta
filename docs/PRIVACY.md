# Phase 5 · Local privacy processing

## Setup on Windows

Use only synthetic data while evaluating the policy. The model runs in FastAPI on the local computer. Supabase already stores the original conversations. No third-party generative or embedding service is contacted.

1. In the Solvanta project SQL Editor, run [the Phase 5 migration](../supabase/migrations/20261229000100_privacy.sql) once after the first three migrations. It adds three application tables plus a private worker credential table. It does not rewrite original messages.
2. In a separate SQL Editor query as database owner run `select credential from solvanta_private.privacy_worker;`. This is a secret. Do not share it in chat, screenshots, shell commands, frontend files or Git.
3. Stop the development backend using Ctrl+C in its terminal before launching a replacement. From the Solvanta root use the first command below. Paste only the returned UUID at the hidden prompt. Clear the clipboard and close the query result. The launcher sets SOLVANTA_PRIVACY_WORKER only for the process lifetime. Each restart needs the secret again.
4. Start Vite in a second PowerShell window if it is not already running. Sign in as the existing admin, open [Privacy Center](http://localhost:5173/admin/privacy) and try a fictional preview first.

```powershell
.\backend\start-privacy.ps1
```

```powershell
npm.cmd --prefix frontend run dev
```

The ordinary backend launcher still supports admin text preview without the credential. Batch functions require both the server credential and an authenticated administrator. The credential grants no Supabase service role privileges. Only use your own trusted local project URL. If exposed, rotate it in SQL Editor with `update solvanta_private.privacy_worker set credential=gen_random_uuid() where singleton;`, then restart FastAPI with the new value.

## Walkthrough

Run Historical imports. The original fixture yields 1,410 message records plus 200 ticket details records. Try Pause after batch and Resume. Each call processes at most 40 items. A new run skips unchanged passes. Blocked items are retried. Choose Live tickets to process existing customer conversations separately. New or edited data is pending until a new run, including data added during another run. The browser drives this process. No background daemon is required. A run can be resumed by its original admin using the same policy.

The counts on the overview include both scopes. The detection counts describe merged replacement regions, not unique people. Blocked entries show status and internal identifiers. A failed record means analysis could not finish. A quarantined record triggered a residual check. Neither stores an output string. Inspect sanitized samples privately because the detector can miss information.

## How a record is processed

1. The database creates a run snapshot of source IDs and SHA-256 fingerprints. It skips only unchanged passes for the same policy. Fingerprints detect edits and are not anonymization.
2. FastAPI fetches raw text for the next batch through an authenticated, worker-gated function. Browsers never receive the raw batch. A shared local English model limits memory usage. A missing model stops processing.
3. Presidio and spaCy identify likely people, phone numbers, payment cards, IP addresses and US identifiers. Local rules add names in context, email, phone, account references, common credential assignments, bearer strings, test payment references, contextual Aadhaar/PAN-like values, bank accounts and some street addresses.
4. Overlapping spans are combined before replacement. Passwords and tokens take precedence. Narrow product, version and error-code patterns suppress incorrect name matches only. An identifier inside a secret assignment is still protected.
5. Presidio Anonymizer replaces text with placeholders. A residual pattern scan can block suspicious outputs. No raw-output fallback is provided. Batch saves compare source fingerprints again. Stale rows are excluded from current reads.
6. Future AI integrations must obtain current, complete, passed data for the whole thread, including ticket details. The local for_ai guard checks status and policy only. It cannot independently establish source freshness. No external AI integration is implemented here.

## Limits and operations

This is best-effort English de-identification. Missing context, lowercase names, non-English text, international addresses, split secrets, unusual encodings and identifying combinations may be missed. Some technical data may be over-redacted. Overlapping matches can change category counts. The preview accepts 4,000 characters, and each batch input accepts 20,000 characters. Oversized records are blocked, never truncated. Repeated placeholders do not preserve identity. No mapping to original values is kept in the privacy tables.

Treat originals and outputs as sensitive. Keep request body logging and third-party tracing disabled. Never display the worker header in logs. Increase POLICY whenever the model, recognizers or replacement rules change. Reprocess both scopes before downstream use. Use representative held-out tests and human review before any deployment. These results do not demonstrate regulatory compliance.
