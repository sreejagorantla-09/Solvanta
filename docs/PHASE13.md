# Phase 13 · Analytics and evaluation

Run [the migration](../supabase/migrations/20270106000100_evaluation.sql) once in Supabase SQL Editor. Sign in as an administrator. Open [Analytics](http://localhost:5173/admin/analytics) and compare counts with the tickets table. In [Evaluation](http://localhost:5173/admin/evaluation), select **Latest local report**, click **Save run to history**, then reopen the saved run. Saving identical JSON twice reuses its ID. The latest 50 saved runs appear in the selector. The local file belongs on the API host. Saving imports an existing measurement and does not run models.

## Live measures

All live totals use support tickets, excluding historical imports. Counts cover all dates except the 30-day UTC creation chart.

- Total counts every ticket. Open counts just the open status. Resolved includes closed. Escalated counts distinct unresolved tickets with an unhandled referral. These counts overlap and omit some intermediate states.
- Mean resolution hours averages the interval from creation to recorded resolution for currently resolved or closed tickets with timestamps. Reopened cases can include time between cycles.
- Category and priority count current assignments across all tickets. Missing labels use Other or Unknown.
- Acceptance divides approved and edited suggestions by all approved, edited and rejected suggestions.
- Human review divides human-review routing decisions by suggestions with a decision. This measures routing, even if review is pending.
- Confirmed automatic resolution divides automatic resolution events with positive feedback by all automatic events, including unanswered ones.
- Reopening divides tickets with a reopening timestamp by those with resolution or reopening evidence, including resolved and closed statuses. Each ticket counts once. A missing denominator gives no rate.

## Offline benchmark 1

[Original measured report](../data/evaluation/benchmark/baseline-13.json) · [Updated comparison](PHASE17.md) · [Test set](../data/evaluation/benchmark/test.json) · [Calibration](../data/evaluation/benchmark/calibration.json)

Only 160 verified cases from the 200 synthetic histories were searchable. The 20 calibration and 100 test prompts stay outside the index. They share authored scenarios with the corpus and are not an independent sample of real customers. Structured product, version, OS and code fields supplied by the scenarios give metadata filtering an advantage. Live promoted tickets are excluded.

For 80 queries with relevant results, precision counts relevant hits divided by K, recall counts hits divided by all labeled matches, and reciprocal rank gives 1 divided by the first correct position or zero for a miss. Average each across queries. The dashboard also shows K of 1 and 3. For 20 other queries, count correct empty lists separately.

| Retrieval | Precision@5 | Recall@5 | MRR@5 | Correct empty |
|---|---:|---:|---:|---:|
| Keyword | 6.75% | 29.79% | 0.135 | 9/20 |
| Semantic | 17.25% | 36.35% | 0.278 | 9/20 |
| Hybrid | 21.50% | 41.04% | 0.303 | 8/20 |
| Hybrid with metadata | 33.00% | 93.33% | 0.963 | 18/20 |
| Fixed chunks | 8.50% | 25.17% | 0.165 | 9/20 |

Short lists leave empty precision slots. Some code queries have more than five relevant histories. Q079 and Q080 returned unrelated matches for unseen issues. Privacy suppression can also produce empty lists. The chunk baseline ranks each parent by its best 64-character opening fragment, losing thread context. Metadata retrieval averaged 125.5 ms with 187.9 ms at the 95th percentile. These local CPU measurements include preparation and ranking, exclude network and answer generation, and mix in-memory and PGlite execution.

Triage got 76/100 categories right. Macro F1 averaged the harmonic mean of precision and recall across categories, giving each equal weight (0.726). Escalation caught 51/51 required cases but only 51/89 referrals were required. The 38 extra referrals included 22 without compatible evidence, 11 risk or privacy restrictions and five missing technical details.

All seven drafts cited a labeled match and passed a literal instruction support check. This small automated check cannot establish full answer correctness. Five simulated automatic replies passed the gates. Zero of 89 unsafe cases triggered automatic replies and zero of five synthetic privacy probes exposed the target value in checked outputs. No messages were delivered.

Calibration replay kept other gates in place. Raising the automatic cutoff from 90 to 95 removed the only automatic case. Eighteen of 20 cases escalated. There is too little evidence to change the existing 65/90 thresholds. Collect more borderline cases and separately test missing or incorrect metadata before reconsidering.

## Reproduce locally

Use PowerShell from the project root with project dependencies and local models installed. Stop if a command fails. The scripts regenerate synthetic labels, temporary inputs, matches and the local report. Save any prior report first. Timing and measurement timestamps will vary.

```powershell
Push-Location backend
.\.venv\Scripts\python.exe -m scripts.build_benchmark
.\.venv\Scripts\python.exe -m scripts.benchmark_inputs
Pop-Location
Push-Location frontend
node tests/ingestion.mjs --embeddings --benchmark
Pop-Location
Push-Location backend
.\.venv\Scripts\python.exe -m scripts.score_benchmark
.\.venv\Scripts\python.exe -m pytest --capture=sys -q -W error
Pop-Location
Push-Location frontend
node tests/portals.mjs
npm.cmd run build
Pop-Location
```
