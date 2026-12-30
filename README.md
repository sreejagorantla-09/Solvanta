# Solvanta · Intelligent Ticket Resolution

## Solution

Solvanta helps support agents find fixes that worked for customers with the same product, app version and operating system. It searches verified conversations and shows the original messages alongside each suggested fix. Agents can check what the customer already tried, ask for missing details or refer the issue to a specialist.

![Solvanta homepage showing a support conversation](docs/screenshots/home.png)

| Customer portal | Agent workspace | Admin dashboard |
|---|---|---|
| [![Customer tickets](docs/screenshots/customer.jpg)](docs/screenshots/customer.jpg) | [![Agent queue](docs/screenshots/agent.jpg)](docs/screenshots/agent.jpg) | [![Admin overview](docs/screenshots/admin.jpg)](docs/screenshots/admin.jpg) |

## Tech stack

| Component | Technologies | Purpose |
|---|---|---|
| Frontend | React, TypeScript, Tailwind CSS, Recharts | Ticket conversations, agent queues and analytics |
| Backend | Python, FastAPI, Pydantic | API requests, input validation and ticket workflows |
| Authentication and storage | Supabase Auth, PostgreSQL, pgvector | Role-based access, ticket history and vector search |
| AI and retrieval | MiniLM, Qwen 2.5, ONNX Runtime | Semantic matching, ticket classification and suggested replies |
| Privacy | Microsoft Presidio, spaCy | Detect and mask personal information before indexing |

## Development tools

- **VS Code and PowerShell** for editing code and running project scripts
- **Vite, npm and pip** for frontend builds and dependency management
- **pytest and PGlite** for backend and database tests
- **Supabase SQL Editor** for database migrations and verification
- **Git, GitHub Desktop and GitHub** for version control and publishing

## Workflow

1. **Submit a ticket.** The customer describes the issue and adds details such as the app version, operating system and error code.
2. **Review triage.** An agent claims the ticket and reviews the suggested category and priority.
3. **Find similar cases.** Solvanta combines keyword search, semantic similarity and exact error codes, then uses product and version details to rank verified fixes.
4. **Respond or escalate.** The agent checks the evidence and can approve a suggested reply, write a response, ask a follow-up question or involve a specialist.
5. **Confirm and close.** The customer confirms the fix and the agent closes the ticket. If the issue returns, the customer can reopen the same conversation.

Administrators manage historical imports, review knowledge processing and monitor retrieval quality across tickets.
