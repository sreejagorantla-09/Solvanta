# Solvanta

Solvanta helps support agents find fixes that worked in similar tickets. Each suggested fix links back to the original conversation so agents can check the evidence before replying.

![Solvanta homepage showing a support conversation](docs/screenshots/home.png)

| Customer portal | Agent workspace | Admin dashboard |
|---|---|---|
| [![Customer tickets](docs/screenshots/customer.jpg)](docs/screenshots/customer.jpg) | [![Agent queue](docs/screenshots/agent.jpg)](docs/screenshots/agent.jpg) | [![Admin overview](docs/screenshots/admin.jpg)](docs/screenshots/admin.jpg) |

## Workflow

1. A customer submits a ticket with the symptoms and any error codes.
2. An agent reviews the suggested category and priority.
3. Solvanta searches verified cases by symptoms, error code, product version and operating system.
4. The agent reviews the evidence, replies to the customer or escalates the issue.
5. The customer confirms the fix and the agent closes the ticket. Either can reopen it.

Admins manage the knowledge base and track search quality.

## Tech stack

| Layer | Technologies |
|---|---|
| Frontend | React, TypeScript, Tailwind CSS, Recharts |
| Backend | Python, FastAPI, Pydantic |
| Data and authentication | PostgreSQL, pgvector, Supabase Auth |
| AI and search | MiniLM, Qwen 2.5, ONNX Runtime |
| Privacy | Microsoft Presidio, spaCy |

## Development tools

- **Editor and terminal** · VS Code, PowerShell
- **Build and packages** · Vite, npm, pip
- **Testing and database** · pytest, PGlite, Supabase SQL Editor
- **Version control** · Git, GitHub Desktop, GitHub
