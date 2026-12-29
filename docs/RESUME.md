# Solvanta | Résumé copy

**Solvanta — AI-assisted support desk**
React, TypeScript, FastAPI, Supabase, PostgreSQL, pgvector, MiniLM, Qwen

- Built customer, agent and admin workflows for ticket assignment, threaded replies, escalations and resolution feedback using React, FastAPI and Supabase.
- Combined PostgreSQL full-text search, pgvector similarity and technical metadata to retrieve supporting cases from 160 verified synthetic histories.
- Evaluated five retrieval approaches on 100 synthetic queries. Adding metadata to hybrid search raised mean Recall@5 from 41.04% to 93.33% on the 80 answerable queries.

### One-line version

Built a full-stack support desk that retrieves relevant cases, validates cited fixes and lets agents review AI-assisted replies before sending.

### Interview opening

“When a customer says an app crashes after an update, the most similar complaint can still have a different cause. I built Solvanta to let agents check the product, version and source conversation before recommending a fix. I tested how often the right evidence appeared in the first five results and looked separately at cases where the system should return nothing.”

### Evidence to keep handy

[Benchmark methodology](PHASE13.md) · [Raw scores](../data/evaluation/benchmark/report.json) · [Workflow verification](PHASE14.md)

Use the bullets that reflect your contribution. The benchmark measures retrieval on synthetic data. It does not establish customer satisfaction, time saved or a production resolution rate.
