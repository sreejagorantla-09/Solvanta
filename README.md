<h1>Solvanta<br><sub>Intelligent Ticket Resolution</sub></h1>

Solvanta helps support agents find fixes that worked in similar tickets. Each suggested fix links back to the original conversation so agents can check the evidence before replying.

![Solvanta homepage showing a support conversation](docs/screenshots/home.png)

| Customer portal | Agent workspace | Admin dashboard |
|---|---|---|
| [![Customer tickets](docs/screenshots/customer.jpg)](docs/screenshots/customer.jpg) | [![Agent queue](docs/screenshots/agent.jpg)](docs/screenshots/agent.jpg) | [![Admin overview](docs/screenshots/admin.jpg)](docs/screenshots/admin.jpg) |

## Key features

- **AI triage** suggests a category and priority for each ticket.
- **Hybrid search** combines keywords, semantic similarity and exact error codes to find relevant fixes.
- **Agent review** lets agents inspect the evidence and edit suggested replies before sending.
- **Automatic escalation** routes sensitive cases to specialists.
- **Role-based dashboards** give customers, agents and admins separate views of their work.

## Performance metrics

| Metric | Change tested | Baseline | Improved |
|---|---|---:|---:|
| [Recall@5](docs/PHASE13.md) | Added product, version and system details to hybrid search | 41.04% | **93.33%** |
| [Triage category accuracy](docs/PHASE17.md) | Revised classification rules | 76% | **95%** |

Both benchmarks used synthetic data. Recall@5 measures the share of relevant cases found in the top five results, averaged over 80 answerable queries. Triage accuracy covers all 100 tickets.

## Workflow

```mermaid
flowchart TD
    A([Customer submits a ticket]) --> B[Agent reviews category and priority]
    B --> C[Solvanta searches verified cases]
    C --> D{Enough evidence?}
    D -->|Yes| E[Agent reviews the suggested fix]
    D -->|No| F[Agent escalates for specialist review]
    E --> G[Agent sends a proposed fix]
    F --> G
    G --> H{Customer confirms the fix?}
    H -->|Yes| I([Agent closes the ticket])
    H -->|No| J[Customer shares more details]
    J --> B

    classDef endpoint fill:#5B4632,stroke:#5B4632,color:#FFFFFF
    classDef step fill:#FFF9EF,stroke:#BCA58C,color:#402F22
    classDef decision fill:#F4D9A0,stroke:#C8792C,color:#402F22
    class A,I endpoint
    class B,C,E,F,G,J step
    class D,H decision
```

Customers and agents can reopen closed tickets. Admins manage the knowledge base and track search quality.

## How Solvanta uses RAG

**Retrieval-Augmented Generation (RAG)** helps Solvanta draft replies using verified fixes from past tickets.

1. **Retrieve** — Find similar cases using keywords, error codes and semantic search.
2. **Rank** — Prioritize matches for the same product, version and operating system.
3. **Generate** — Draft a reply from the retrieved evidence and link it to the original conversation for agent review.

If the evidence is insufficient, Solvanta asks for more details or routes the ticket to a specialist.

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
