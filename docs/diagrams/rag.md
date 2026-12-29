# From historical evidence to a reply

```mermaid
flowchart TD
  A[Import synthetic conversations] --> B[Sanitize and check source verification]
  B -->|Unsafe or unverified| X[Exclude from retrieval]
  B -->|Eligible| C[Extract structured knowledge]
  C --> D[Embed with MiniLM and store in pgvector]
  E[New ticket and replies] --> F[Privacy checks and triage]
  F -->|Blocked| H[Human review]
  F -->|Eligible| G[Search keywords, meaning and exact codes]
  D --> G
  G --> I[Combine ranks and check technical compatibility]
  I -->|Insufficient evidence| H
  I -->|Supported action| J[Qwen wording selection or template]
  J --> K[Validate action, citation and current evidence]
  K -->|Unsafe or stale| H
  K -->|Valid| L{Routing policy}
  L -->|Review| H
  L -->|Eligible and enabled| M[Deliver reply]
  H -->|Agent approves, edits or writes manually| M
  M --> N[Customer feedback or reopening]
  N -->|Eligible reviewed resolution| P[Knowledge promotion]
  P --> C
```

An agent can also reject a draft or escalate. A reopened or withdrawn source requires rechecking its eligibility. [Retrieval](../RETRIEVAL.md) · [Draft validation](../GENERATION.md) · [Resolution policy](../RESOLUTION.md)
