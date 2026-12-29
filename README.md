# Solvanta · Intelligent Ticket Resolution

Solvanta helps support agents answer a practical question. **Has this issue been solved before on the same product and version?** Agents can inspect the original evidence, review a suggested action and follow the ticket through customer confirmation or reopening.

![Solvanta homepage showing an example support conversation](docs/screenshots/home.png)

[Project walkthrough](docs/PROJECT_OVERVIEW.md) · [Five-minute demo](docs/DEMO_SCRIPT.md) · [Sign-in screen](docs/screenshots/login.png) · [Windows setup](#windows-setup)

## Dashboard gallery

Select a screenshot to view it at full size. These dashboards use demonstration records.

| Customer · Track tickets | Agent · Review assigned work | Admin · Monitor knowledge processing |
|---|---|---|
| [![Customer ticket overview](docs/screenshots/customer.jpg)](docs/screenshots/customer.jpg) | [![Agent workspace](docs/screenshots/agent.jpg)](docs/screenshots/agent.jpg) | [![Administration overview](docs/screenshots/admin.jpg)](docs/screenshots/admin.jpg) |

## How it works

| Layer | Responsibility |
|---|---|
| React and TypeScript | Customer conversations, agent queues and administrator tools |
| FastAPI and Supabase Auth | Identity checks and role-specific operations |
| PostgreSQL and pgvector | Ticket history, searchable knowledge and evidence links |
| MiniLM and Qwen | Semantic matching and constrained wording of supported actions |

[System architecture](docs/diagrams/architecture.md) · [Database relationships](docs/diagrams/database.md) · [RAG workflow](docs/diagrams/rag.md)

## Retrieval results

The offline benchmark searched 160 verified synthetic cases. The first three metrics average over 80 answerable queries. The last column covers 20 additional queries with no labeled answer.

| Search | Precision@5 | Recall@5 | MRR@5 | Correct empty results |
|---|---:|---:|---:|---:|
| Keyword | 6.75% | 29.79% | 0.135 | 9/20 |
| Semantic | 17.25% | 36.35% | 0.278 | 9/20 |
| Hybrid | 21.50% | 41.04% | 0.303 | 8/20 |
| Hybrid with metadata | 33.00% | 93.33% | 0.963 | 18/20 |
| Fixed chunks | 8.50% | 25.17% | 0.165 | 9/20 |

The synthetic prompts share scenarios with the corpus and supply structured technical fields. These results measure evidence retrieval. Customer resolution rates and real-world performance remain unmeasured. [Methodology](docs/PHASE13.md) · [Recorded results](data/evaluation/benchmark/report.json)

## Triage and review

On the same 100 synthetic queries, revised triage rules increased classification accuracy from 76% to 95%. Agents could request clarification on 18 cases previously sent to specialists. All 51 labeled specialist cases still escalated. [Results and limitations](docs/PHASE17.md)

## Local development

Start with the [Windows setup below](#windows-setup), then follow the [complete setup, API guide, demo and deployment checklist](docs/RELEASE.md). See the [verification report](docs/PHASE14.md) for test coverage and open checks. The [early development walkthroughs](docs/EARLY_SETUP.md) cover individual migrations.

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

## Configure Supabase

Copy [.env.example](.env.example) to frontend/.env.local and fill in the project URL and publishable key. Follow [first installation](docs/RELEASE.md#first-installation-on-windows-x64) to apply migrations in order, set up roles and configure the private worker. Use a dedicated Supabase project and synthetic tickets. Keep worker credentials out of frontend settings.

## Run the app

In one PowerShell window from the project root, run

```powershell
.\backend\start.ps1
```

In a second window from the project root, run

```powershell
npm.cmd --prefix frontend run dev
```

Open [Solvanta](http://localhost:5173/), sign in as an administrator for [System status](http://localhost:5173/admin/status) and [API docs](http://localhost:8000/docs). The basic launcher supports health checks. Configure Supabase for accounts and use [the private worker launcher](docs/PRIVACY.md) for protected AI jobs. VITE_ values are public. Never put secrets there.

## Verify

With the API running, use a third PowerShell window at the project root.

```powershell
Invoke-RestMethod http://localhost:8000/api/v1/health
.\verify.ps1
git status --short
```

Expect status ok and PASS local regression suite. The build checks TypeScript before generating frontend/dist. See the [local security and performance review](docs/PHASE18.md) for coverage and limitations.

With the admin System status page open, stop the backend with Ctrl+C and click Check connection. Expect Connection failed. Restart it and click again. Expect Backend connected. Stop both servers with Ctrl+C when done.

Optional automated check with both servers stopped and Chrome or Microsoft Edge installed at the standard Windows path

```powershell
backend\.venv\Scripts\python.exe backend\tests\browser_check.py
```

See [learning journal](docs/LEARNING_JOURNAL.md), [architecture](docs/ARCHITECTURE.md) and [progress](docs/PROGRESS.md).
