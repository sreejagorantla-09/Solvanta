# Phase 8 · Retrieval Lab

Run supabase/migrations/20270101000100_retrieval.sql once after Phase 7 in the same project's Supabase SQL Editor. It adds two indexes and two functions. Existing records and vectors stay in place. Keep the existing worker and frontend running. Agents can open Retrieval Lab from the ticket dashboard and administrators from Historical imports or Embedding Center. The direct route is http://localhost:5173/retrieval.

## Try it with synthetic complaints

1. Search for "ConnectHub 2.4 on Android 14 closes at launch ERR_504" in Hybrid. Expect HIST-0048. Inspect its technical context and expand Explain ranking and View evidence.
2. Change ConnectHub to TaskFlow. No verified startup crash matches TaskFlow on Android 14 in this corpus. An empty result is appropriate.
3. Use Exact code with err_504. Several issue families share this code. ERR_5040 must not match ERR_504. The required code field is a strict constraint in any mode.
4. Switch between semantic, keyword and hybrid on a paraphrase. Disable compatibility to inspect the effect of metadata. Filter fields still apply. Customer accounts should receive 403 at both endpoints.

## How it works

The React form sends a POST body to /api/v1/retrieval/search. FastAPI checks the agent or admin role, bounds input size and sanitizes the complaint locally. It removes redaction placeholders and rejects unsafe filters. Requests are never stored in history. The SQL function also checks the worker and staff role. It reads current verified records with complete privacy passes. Evidence is fetched separately via GET /api/v1/retrieval/evidence/{ticket UUID} with the same eligibility checks. No suggestions are created or sent.

- Semantic search embeds the complaint using the Phase 7 provider. Only matching source revisions, input hashes and model versions contribute. Cosine below 0.30 contributes nothing. This is a provisional cutoff.
- Keyword search uses PostgreSQL English stemming on issue and symptoms. It joins escaped query terms with OR and ranks by ts_rank_cd. Unlike a web search string, quotation marks and minus signs do not act as query operators.
- Exact search compares complete normalized codes against the array. Free text detects common prefixed identifiers containing digits. Use the required code field for other identifiers. A code-only hybrid query uses exact matching to avoid approximate matches to a different code.
- The SQL layer returns at most 100 semantic and 100 keyword candidates plus exact hits, merged by knowledge ID. An eligible case without a current vector can still match by keyword or code.
- Explicit product, version, system, severity, category and code filters require exact values ignoring case. Verified status and current privacy checks are mandatory. The optional compatibility check recognizes the five demo products, common OS names and four complaint families. A single unambiguous family rules out conflicting categories. Other requires supporting symptom text. Different products or OS families are excluded. Different versions can remain with a warning. Ambiguous hints are left unset. Missing fields earn a small penalty.
- Each contributing list adds 1 / (60 + rank). Equal scores share a rank, including code matches. Each matching hint adds 0.002, a version mismatch costs 0.002 and an unknown costs 0.001. Exact filters apply even with compatibility off. Source ID breaks ties. Scores are relative relevance signals. An identical symptom may have multiple causes.
- This lab supports staff investigation only. Neither the provisional cutoff nor the English rules guarantee that an unfamiliar case is safe to answer. Review evidence and keep using fictional data.

## Running locally on Windows

Start the backend using .\backend\start-privacy.ps1 from the project root. In a second PowerShell window run npm.cmd run dev from frontend. For automated tests, use these commands from the root with Phase 7 dependencies and model installed.

```powershell
Push-Location backend
.\.venv\Scripts\python.exe -m pytest --capture=sys -q -W error
Pop-Location
Push-Location frontend
npm.cmd run build
node tests/ingestion.mjs --embeddings --retrieval
Pop-Location
```

The last command runs the actual sanitizer, extractor, MiniLM encoder, PostgreSQL search functions in PGlite, and Python ranking. It uses an isolated temporary database. It does not update Supabase. Search latency here measures the SQL call including serialization, excluding model inference, authentication and hosted network time.
