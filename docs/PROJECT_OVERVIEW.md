# Solvanta | Project walkthrough

A customer reports that an app closes on launch after an update. Searching for “crash” finds dozens of tickets. A fix for the wrong Android version could make the answer worse. Solvanta helps an agent check which earlier cases match, see the source conversation and decide whether to send a reply.

## Follow one ticket

1. **Customer.** Sign in, submit the symptom and add the product, version, OS and error code when known. The conversation preserves follow-up attempts such as clearing the cache.
2. **Agent.** Claim a ticket, inspect triage and compare retrieved cases. A matching error code is useful, but the agent still needs to check the environment and prior attempts.
3. **Review.** Inspect the proposed action and its evidence. Approve, edit, reject or handle the case manually. A new message or withdrawn source can invalidate earlier work.
4. **Outcome.** The customer can confirm a fix or reopen a ticket. An eligible resolution can enter the knowledge workflow after review.
5. **Administrator.** Manage historical imports, privacy checks, knowledge and embedding jobs. Compare operational analytics with the separate offline benchmark.

## Code tour

| Question | Start here |
|---|---|
| Who can open each workspace? | [Portal routing](../frontend/src/Portal.tsx), [API application](../backend/app), [database policies](../supabase/migrations) |
| Where does a ticket become a search query? | [Triage](../backend/app/rag/triage) and [retrieval](../backend/app/rag/retrieval) |
| How does history become evidence? | [Ingestion](../backend/app/rag/ingestion), [sanitization](../backend/app/rag/sanitization) and [embeddings](../backend/app/rag/embeddings) |
| What controls a reply? | [Generation](../backend/app/rag/generation) and [agent review](../frontend/src/pages/ResolutionAssistant.tsx) |
| How can I reproduce checks? | [Verification script](../verify.ps1) and [benchmark instructions](PHASE13.md) |

## Design decisions

PostgreSQL keeps searchable knowledge beside its source relationships. pgvector adds semantic similarity while SQL handles exact codes, permissions and technical filters. This keeps a small corpus easy to inspect. It leaves large-scale latency and concurrency untested.

Local models reduce the need to send ticket text to an external generation provider. Supabase still hosts the database and identity service. Use synthetic data for demonstrations. Privacy checks can miss identifiers.

## Evidence and limitations

On the [saved synthetic benchmark](../data/evaluation/benchmark/report.json), hybrid retrieval with metadata returned an empty list for 18 of 20 queries with no labeled answer. Two still returned results. Triage caught 51 required referrals. [Phase 17](PHASE17.md) reduced extra referrals from 38 to 20 by sending 18 cases to agents for clarification. A useful next experiment would remove version and OS fields from a copy of the test set, hold the index fixed and compare recall and incorrect referrals. This experiment has not been run.

[Architecture](diagrams/architecture.md) · [Data model](diagrams/database.md) · [RAG workflow](diagrams/rag.md) · [Five-minute demo](DEMO_SCRIPT.md)
