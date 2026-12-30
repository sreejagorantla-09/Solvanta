# Solvanta setup and operations

## First installation on Windows x64

1. Install Python 3.12 and Node.js with npm. Follow [Windows setup](#windows-setup) below. The model installers download MiniLM and Qwen and verify their files. Retain the backend .models directory locally.
2. For a **new** dedicated Supabase project, follow [database setup](DATABASE.md) for the foundation, authentication URLs and public settings. Run the remaining SQL files from [migrations](../supabase/migrations) in ascending filename order, one complete file per SQL Editor run. Check each result before proceeding. On an existing installation, apply only missing migrations. Phase 14 has no new migration.
3. Use separate confirmed test accounts for customer, agent and administrator. Keep a second customer for isolation testing. Assign staff roles only to verified test identities following the database guide. Keep email confirmation enabled. Never share credentials.
4. Follow [worker setup](PRIVACY.md) to obtain the private worker UUID from your own project. From the root in PowerShell, launch the full server and enter the UUID at the hidden prompt. The basic start.ps1 launcher is an alternative for use without protected jobs.

```powershell
.\backend\start-privacy.ps1
```

In a second PowerShell window run

```powershell
npm.cmd --prefix frontend run dev
```

5. As an administrator, open [System status](http://localhost:5173/admin/status) and check for Backend connected. This tests HTTP reachability only. [Sign in](http://localhost:5173/login) to check Supabase. As admin, open Historical imports, validate [the example file](../data/synthetic/historical_tickets.json), then import once. Process historical records in Privacy Center, then Knowledge base, then Embedding Center. Each step consumes the last step's output. The clean fixture has 200 threads, 1,410 messages and 160 source-verified cases. Live promotions can increase counts.
6. Run the [verification checklist](PHASE14.md). Stop development servers using Ctrl+C. Keep the working directory and secrets out of shared screenshots.

## How the application fits together

```text
Browser → Supabase Auth → user session
Browser → FastAPI → verify session and role → PostgreSQL policies and functions
Historical threads → privacy checks → verified knowledge → pgvector
New ticket → triage → retrieval → evidence checks → review or escalation
Agent reply → customer feedback → reviewed knowledge → analytics
```

An embedding represents text as numbers so similar issues can be compared. Retrieval combines word matches, those numbers and technical details. A similar symptom alone does not establish the same cause. Only compatible evidence should support a draft. Automatic delivery remains opt-in. See [architecture](ARCHITECTURE.md), [retrieval](RETRIEVAL.md), [triage](TRIAGE.md), [generation](GENERATION.md) and [decision rules](RESOLUTION.md).

## API guide

Use [interactive API documentation](http://localhost:8000/docs) for exact request and response schemas. Paths below are relative to /api/v1. The browser includes a Supabase bearer token for protected requests. FastAPI obtains the profile and forwards the signed-in identity to the database. The worker credential stays on the server.

| Screen | Request | What happens |
|---|---|---|
| Status and account | GET /health and GET /auth/me | Check connectivity, then the verified role |
| Customer desk | POST /tickets, GET /tickets, GET or POST /tickets/{id}/messages | Create a thread and read or add messages |
| Agent queue | GET /tickets/queue, PATCH /tickets/{id}/assignment | Find and claim a ticket |
| Ticket review | POST /tickets/{id}/triage and /triage/review under the ticket | Assess and review classification |
| Evidence | POST /retrieval/search | Rank permitted historical sources |
| Agent response | POST /tickets/{id}/suggestions then /tickets/{id}/suggestions/review | Generate and review a private draft |
| Lifecycle | POST /tickets/{id}/feedback, PATCH /tickets/{id}/status, DELETE /tickets/{id}, POST /tickets/{id}/reopen | Confirm, close, archive and reopen |
| Administration | GET /admin/portal/overview and /admin/portal/users | Read totals and permitted user records |
| Import | POST /admin/ingestion/validate then /admin/ingestion/import | Check a synthetic file before saving |
| Processing | POST /admin/privacy/runs, /admin/privacy/runs/{job}/process, /admin/knowledge/process and /admin/embeddings/process | Process bounded batches in order |
| Reporting | GET /admin/reports/analytics, POST /admin/reports/import, GET /admin/reports/history | Show live counts and save or retrieve measured runs |

### Troubleshooting

- Connection refused — verify both terminals are running. Check the exact browser origin, API URL and port.
- 401 — sign in again. 403 — check the verified role, assignment and worker configuration. Do not promote an unrelated account to resolve an error.
- 409 — reload the ticket and review the latest messages before repeating an action. 422 — check required fields, lengths and supported values.
- 429 — wait for Retry-After before resuming. 503 — check Supabase connectivity, project settings, migration state and worker availability.
- Empty retrieval — check verified counts, model revision, privacy quarantine and product compatibility before changing thresholds.

## Deployment rehearsal

Use a staging project first. Record the code revision and applied migrations, back up data, and rehearse restoring to a separate instance. Keep production and test identities separate.

1. Build the frontend with the target public VITE_API_URL (HTTPS API origin without /api/v1), VITE_SUPABASE_URL and VITE_SUPABASE_PUBLISHABLE_KEY set at build time. Run npm.cmd --prefix frontend run build. Serve only frontend/dist over HTTPS with unknown application routes falling back to index.html. Configure Supabase site and login redirect URLs for that origin.
2. Install the tested backend runtime on a compatible host. The pinned inference wheel targets Windows x64 Python 3.12. Provision models and the synthetic report at data/evaluation/benchmark/report.json relative to the project root. Do not expose the project root over HTTP.
3. Inject SUPABASE_URL, SUPABASE_PUBLISHABLE_KEY and SOLVANTA_PRIVACY_WORKER into the backend process via the host's secret settings. Set FRONTEND_ORIGIN to the exact HTTPS frontend origin without a trailing slash. Leave SOLVANTA_AUTO_SEND unset. The following example binds to a local reverse proxy on the same machine.

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

4. Configure TLS, trusted proxy addresses, request size limits, shared rate limiting and redacted monitoring. Avoid logging request bodies, search terms, authorization headers and worker credentials. Check capacity with representative workloads before increasing worker count. Each worker can load its own models.
5. Check health, sign-in, role separation, a fictional ticket and a reviewed draft before routing traffic. Monitor error rates, slow jobs, unresolved referrals and privacy failures. On regression stop new writes, restore the previous compatible app and frontend configuration, and verify counts. For incompatible schema changes, rehearse recovery on a restored copy and reconcile later writes before switching. Never replay the foundation SQL on an existing project.

## Windows setup

Open PowerShell in the Solvanta folder. For a fresh copy, use Python 3.12 and Node.js compatible with Vite 8 (tested with Node 26.13.1). If Windows opens the Store, install Python 3.12 and reopen PowerShell. The explicit interpreter path below bypasses the Store shortcut. Adjust it for a custom installation.

```powershell
$python = "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe"
& $python --version
node --version
npm.cmd --version
git --version
& $python -m venv backend\.venv
backend\.venv\Scripts\python.exe -m pip install --upgrade "pip>=26.2"
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.lock
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements-triage.txt
backend\.venv\Scripts\python.exe backend/app/rag/embeddings/model.py
backend\.venv\Scripts\python.exe backend/app/rag/triage/model.py
npm.cmd --prefix frontend ci
```

The Python lock records the tested versions. requirements.txt lists the direct dependencies and their allowed ranges. npm ci uses package-lock.json. The virtual environment keeps Python packages separate from other projects. Calling its interpreter directly avoids changing PowerShell script permissions.
