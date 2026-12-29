# System architecture

```mermaid
flowchart LR
  subgraph Desktop
    UI[React + TypeScript]
    API[FastAPI]
    AI[Local privacy and AI workers]
  end
  subgraph Supabase
    Auth[Auth]
    DB[(PostgreSQL + pgvector)]
  end
  UI -->|Sign in| Auth
  Auth -->|Session| UI
  UI -->|Bearer token and request| API
  API -->|Verify identity| Auth
  API <-->|Profile, ticket access and SQL functions| DB
  API <-->|Protected processing| AI
  AI -->|MiniLM and Qwen| Models[Local model files]
```

The browser chooses which controls to show. FastAPI and database policies enforce access. The React and Python processes run locally. The configured Supabase project hosts identity and storage. [Run locally](../RELEASE.md).
