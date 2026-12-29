# Core data relationships

```mermaid
erDiagram
  profiles ||--o{ tickets : submits
  profiles o|--o{ tickets : handles
  profiles ||--o{ ticket_messages : writes
  tickets ||--o{ ticket_messages : contains
  tickets ||--o{ ai_suggestions : receives
  ai_suggestions ||--o{ retrieval_results : cites
  knowledge_records ||--o{ retrieval_results : supports
  historical_tickets ||--o{ historical_ticket_messages : contains
  historical_tickets o|--o| knowledge_records : supplies
  tickets ||--o{ resolution_feedback : receives
  tickets ||--o{ escalations : triggers
```

Read each branch from left to right. A ticket has one customer and may have no assigned agent. A suggestion can cite several knowledge records through retrieval results. Historical imports stay separate from active tickets. The diagram omits job, audit and evaluation tables. See the [migrations](../../supabase/migrations) for constraints and later schema changes.
