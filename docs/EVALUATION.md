# Evaluation

Phase 1 checks connectivity and browser access rules. These checks measure no AI performance.

See [Phase 13 results and reproduction instructions](PHASE13.md) for measured retrieval, triage, safety and escalation outcomes on separate synthetic queries.

## Phase 3 checks

Temporary PostgreSQL tests exercise signup, ownership, agent assignment, access denial, conversations, state changes, feedback, archiving and reopening. The hosted walkthrough demonstrated the customer and assigned agent workflow through reopening SOL-1001. Hosted archive and unauthorized cross-user access checks remain unverified. No AI performance measurements have been made.

## Phase 4 · Local results

The 29 backend tests passed. The temporary database ran all three migrations, inserted 200 JSON records, skipped 200 matching CSV records and skipped 200 repeated JSON records. It recorded three invalid examples, updated one edited thread, invalidated a seeded knowledge record and rolled back a deliberately invalid batch. Customer and agent writes failed. Edge showed the signed-out guard and the health check. The frontend built successfully.

Hosted dashboard verified two runs. JSON inserted 200 and CSV skipped 200. Totals remained 200 tickets, 1,410 messages and 160 source-verified cases. These checks assess ingestion correctness on synthetic templates, not retrieval quality, privacy or effectiveness on real customer complaints.

The learner reported 0 valid and 3 rejected for invalid_tickets.json in the hosted validation preview. This was a validation check only. No third import is counted.

## Phase 5 · Local measurements

Python 3.12.10, spaCy 3.8.21, en_core_web_sm 3.8.0 and Presidio 2.2.366. The comparison uses selected offline Presidio recognizers (person, IP, phone, credit card and US SSN). Email is handled by the added local pattern. Baseline results do not represent every built-in Presidio recognizer.

| Development run | Span precision | Recall | F1 | Cases leaking a complete label | Technical values retained |
|---|---:|---:|---:|---:|---:|
| Selected recognizers, 31 cases | 53.85% | 22.58% | 31.82% | 19/26 | 24/28 |
| Initial combined rules | 82.35% | 90.32% | 86.15% | 0/26 | 26/28 |
| Revised rules r2 | 100% | 100% | 100% | 0/26 | 28/28 |
| Challenge first pass, 12 cases | 100% | 84.62% | 91.67% | 2/10 | 12/12 |
| Challenge after tuning r2 | 100% | 100% | 100% | 0/10 | 12/12 |

Both sets are now regression tests. The first challenge run missed a lowercase caller name and an obfuscated email. The initial combined rules mistook Ticket SOL-1001 and logs.json for names and included quotation marks around some secrets. No examples were removed. Full-label matching can miss partial leakage. No blocked cases on the final labeled suites. These are small English examples used during tuning, not independent validation.

The local r2 run passed 1,410 fictional messages and 200 ticket details. No known injected marker remained in the message scan. All 690 selected technical checks passed. Mean local message processing took 9.07 ms after 6.45 seconds of model loading. A sampled Python working set peaked at approximately 144 MiB. These measurements exclude hosted database and network time. There were 20 access token, 15 name, 9 phone, 9 account, 9 address, 8 payment card, 8 API key and 8 email replacement regions. Counts include possible false positives.

79 Python tests passed. PostgreSQL tests used simulated identities and placeholder outputs for storage. They covered role and worker guards, repeated runs, changed policy, changed source and quarantine. The signed-out browser check and frontend build passed. Hosted Privacy Center processing passed 1,610 historical and 5 live demo records with zero failures or quarantines. The historical rerun skipped all 1,610. Samples preserved ERR_504 and TaskFlow version 2.4.1. The detector also masked the support team signature as [NAME], a false positive.

## Phase 6 · Local extraction

The local PGlite integration test ran the actual sanitizer and extractor over 200 fictional tickets. The first run recognized 155 of 160 confirmations. Five repeated a version number containing periods. Comparing the echoed action with the original instruction preserved version 2.4.1. A regression test now covers it.

The corrected run yielded 200 records, 160 verified and 40 unverified. All matched the synthetic labels. All 200 suggested causes remained hypotheses. An unchanged rerun returned no work. Blocking one message hid its record and evidence. Changing the privacy version hid all stale records. The test also checked worker and role guards. This is a development corpus with repeated templates. Agreement with its labels cannot establish accuracy on unseen conversations.

From the project root in Windows PowerShell, run these checks without changing the hosted database.

```powershell
Push-Location backend
.\.venv\Scripts\python.exe -m pytest -q -W error
Pop-Location
Push-Location frontend
node tests/ingestion.mjs --knowledge
npm.cmd run build
Pop-Location
```

### Hosted Phase 6 verification

Knowledge Center saved 200 of 200 eligible historical threads. The filters showed 160 verified and 40 unverified. Repeating extraction saved zero and left the total at 200. Two ERR_504 samples showed different contexts. The Android case linked the patch recommendation and customer confirmation to separate messages and left the suggested regression as a hypothesis. The macOS case recorded a failed storage workaround and left resolution and confirmation empty. This was a spot check on synthetic data.

### Phase 7 · Local CPU and PGlite

103 Python tests passed. The frontend built successfully. Real MiniLM inference and pgvector storage produced 160 normalized 384-dimensional vectors from 200 synthetic threads. Vector values occupied 247,040 bytes excluding other columns and indexes. The next request returned no work. Removing verification reduced coverage to 159. A new model revision required regeneration of all 160. The database rejected invalid dimensions and stale inputs.

Model load took 0.66 seconds and encoding took 2.47 seconds for 160 inputs in one run. A separate Python process with 16 synthetic texts peaked at approximately 204 MiB of working memory. These measurements exclude hosted networking. The browser preview scored startup crash similarity at 0.694 and duplicate billing at 0.085. This example does not measure general retrieval quality. Hosted verification completed. MiniLM generated 160 vectors of 384 dimensions in ten batches of 16. Supabase reported 241.3 KiB of vector values, 40 excluded, zero pending and zero failures. A repeat run saved zero additional vectors and retained all 160.

## Phase 8 · Local retrieval development checks

The independent query file data/evaluation/retrieval/cases.json contains 14 positive examples and three no-match examples. Only the historical corpus was indexed. Labels select relevant records by issue, code, technical context or suggested cause. The suggested cause is a relevance clue, not a proven diagnosis. These cases were used for tuning, so reserve a separate blind test set for Phase 13.

| Method | Precision@5 | Recall@5 | MRR@5 | Correct empty results |
|---|---:|---:|---:|---:|
| Keyword | 0.500 | 0.335 | 0.631 | 2/3 |
| Semantic | 0.771 | 0.465 | 0.881 | 1/3 |
| Hybrid | 0.829 | 0.505 | 0.929 | 2/3 |
| Hybrid with compatibility | 0.829 | 0.505 | 0.929 | 3/3 |

Precision divides relevant hits by five even for shorter lists. Recall divides hits by all labeled matches. MRR averages the reciprocal position of the first relevant result within five, with zero for misses. All three are macro averages over positive queries. Many cases have more than five relevant records, limiting achievable recall. No-match results are scored separately.

The first compatibility rule admitted a sync timeout with the same code and then two unrelated Other records. Requiring compatible symptom evidence removed those false matches. Compatibility improved abstention on this sample without changing the positive averages. Median local SQL call time was 57.6 ms across 51 calls. 111 Python tests and the frontend build passed. Hosted admin smoke tests passed. The ConnectHub 2.4 Android 14 startup crash with ERR_504 returned only HIST-0048. Cosine was 0.807, keyword rank score 0.300, exact code matched and the adjusted score was 0.05718. The seven sanitized messages included the patch recommendation and customer confirmation. Changing the product to TaskFlow returned zero. Exact err_504 filled the top five while ERR_5040 returned zero.

## Phase 9 · Triage

The first rules run missed a takeover phrase. The first hybrid run incorrectly escalated a disappearing app. Added explicit takeover and launch-failure signals and deferred very short ambiguous complaints. The 24 development examples were used for tuning. A separate 12-case synthetic check was authored alongside the final rules. Neither dataset measures production performance.

| Set | Method | Category accuracy | Category macro F1 | Priority accuracy | Priority macro F1 | Escalation recall | Mean seconds |
|---|---|---:|---:|---:|---:|---:|---:|
| Development | Rules | 0.958 | 0.962 | 0.958 | 0.955 | 5/5 | 0.114 |
| Development | Hybrid | 1.000 | 1.000 | 0.958 | 0.955 | 5/5 | 0.849 |
| Separate check | Rules | 0.833 | 0.722 | 1.000 | 1.000 | 4/4 | 0.217 |
| Separate check | Hybrid | 0.917 | 0.852 | 1.000 | 1.000 | 4/4 | 0.781 |

Hybrid recorded 16 model votes on development and 6 on the separate check. Remaining cases used deterministic paths. Timing includes startup and privacy processing averaged across each set, excluding networking. Both methods over-prioritized one PDF preview crash in development. The privacy residual check quarantined a legitimate password-reset complaint in the separate set. It was counted as an incorrect classification and routed to manual review. Both methods produced zero false escalations on the final synthetic runs. Sample sizes are small.

119 Python tests passed, Vite built, and the temporary PGlite integration verified worker restrictions, customer denial, claim gating, routing, acceptance, correction, stale revisions, and escalation deduplication. Live FastAPI exposed the new routes. Hosted SQL and browser verification are pending.

Hosted Phase 9 manual assessment persisted after reload on SOL-1001. Qwen predicted Security with high severity. Rules selected Application crash, high severity and priority, Technical Support. Evidence was Mixed and human review required. Technical details matched TaskFlow 2.4 on Android 14 with ERR_504. The assessment remained unreviewed. Automatic routing and review writes have only been tested locally.

The assigned agent subsequently accepted SOL-1001. Assessment history recorded accept, the panel showed Reviewed with Technical Support, and the ticket remained In Progress with Application crash and high priority.

Hosted automatic triage passed for fictional ticket SOL-1002. Before assignment the agent queue showed Escalated, Security Team and suggested critical priority. The saved priority remained medium pending review. No assignment or review action was taken.

## Phase 10 · Local regression checks

From backend run `.\.venv\Scripts\python.exe -m pytest --capture=sys -q -W error`. From frontend run `node tests/ingestion.mjs --embeddings --generation` with the local models installed. The synthetic test uses a seeded triage decision and temporary PostgreSQL database. It produced one constrained draft from HIST-0048, rejected a forged citation and invalidated stale evidence. Unit tests cover privacy, injection patterns, conflicting actions, inadequate evidence and template fallback. This single positive case does not estimate real-world accuracy.

## Phase 11 · Resolution tests

[Commands and walkthrough](RESOLUTION.md). 149 backend tests passed and the frontend built. The temporary database verified review, duplicate approval rejection, manual and edited messages, referrals, feedback, publication, withdrawal and controlled delivery using a seeded automatic decision. No live messages were sent. Hosted verification and threshold calibration remain pending.
