# Solvanta interview practice

Use the [system map](diagrams/architecture.md) for the first two answers. Then follow a single example through the [retrieval workflow](diagrams/rag.md).

### 1. What problem did you solve?

Support agents often see the same symptom across different environments. Solvanta retrieves earlier cases and shows their technical details and source messages so an agent can check whether the proposed fix applies.

### 2. Why use React, FastAPI and Supabase together?

React handles forms, conversations and review controls. FastAPI verifies the caller and coordinates Python model inference. Supabase supplies identity and PostgreSQL storage. Keeping vector search in PostgreSQL lets the query use relational metadata alongside embeddings.

### 3. Why use retrieval-augmented generation?

A model can produce plausible advice without knowing which release fixed a bug. Retrieval supplies evidence at request time. Updating an eligible knowledge record can change future results without retraining the generator.

### 4. How do you combine search results?

MiniLM encodes meaning, PostgreSQL text search finds shared words and exact matching catches error codes. Each contributing ranked list adds 1 / (60 + rank). Technical compatibility affects the final order. The score ranks results and cannot be interpreted as a probability of success.

### 5. Why can a highly similar case be wrong?

A startup crash on a different product may use the same wording. I would inspect product, version, OS and error code before reusing a step. A missing version is a reason to ask a question when it changes the recommendation.

### 6. How do you reduce invented fixes?

Qwen selects between constrained wordings for a supported action. The server validates the citation, step and wording. A template fallback still needs valid evidence. These checks cannot guarantee that the original case identified the true cause.

### 7. What happens if the customer adds new information?

Earlier evidence can become stale. A changed ticket or withdrawn source can prevent approval of an existing draft. I would recheck the latest conversation, regenerate if appropriate and review again.

### 8. How do you protect tickets?

The API checks the Supabase session and profile. Database policies and protected operations restrict access by ownership and role. I would test direct requests as another customer even when their dashboard already hides the ticket.

### 9. How do you handle sensitive content?

The privacy pipeline checks content before downstream processing and can quarantine unsafe records. Detection can miss unusual identifiers. I use synthetic examples and keep private worker settings outside browser code.

### 10. Why can recall be high while precision is only 33%?

If a query has one relevant case and it appears among five results, recall is 100% and precision at five is 20%. Across the 80 answerable queries, metadata-assisted retrieval averaged 93.33% recall and 33% precision at five. The separate 20 no-match queries test whether the system returns an empty list.

### 11. What is your strongest criticism of the evaluation?

The synthetic questions and histories share authored scenarios. Supplied metadata helps the search. I would test unseen product families and incomplete fields, keep a separate calibration set and ask independent reviewers to label relevant evidence.

### 12. What trade-off did you observe?

The [updated policy](PHASE17.md) caught all 51 required referrals and reduced total referrals from 89 to 71. Agents still need to ask for information on the 18 cases that changed routes. I would measure follow-up time before claiming any time savings.

### 13. What would you investigate before scaling up?

Measure time spent verifying identity, embedding, searching and generating separately. Replay concurrent requests with a larger synthetic corpus. Track tail latency and retrieval quality together before changing the vector index.

### 14. What did testing catch that a happy-path demo could miss?

A repeated import could duplicate data, a stale approval could send obsolete advice and a reopened case could leave outdated knowledge available. The [local checks](../verify.ps1) exercise these failure paths. A hosted test is still needed to verify the actual project's configuration.

**Practice exercise** — Explain why a search can find the correct ticket while the final answer is still unsafe. Use the [evaluation report](PHASE13.md) to support one claim and name one result it cannot establish.
