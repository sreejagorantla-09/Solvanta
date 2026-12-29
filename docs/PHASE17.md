# Phase 17 · Triage and agent clarification

The original policy referred 89 of 100 synthetic tickets to specialists. The updated policy referred 71. All 18 changed cases went to a support agent for clarification. The benchmark does not measure whether those customers subsequently resolved their issues.

| Metric | [Baseline](../data/evaluation/benchmark/baseline-13.json) | [Updated](../data/evaluation/benchmark/report.json) |
|---|---:|---:|
| Category accuracy | 76% | 95% |
| Macro F1 | 0.726 | 0.932 |
| Metadata Recall@5 on 80 answerable queries | 93.33% | 93.33% |
| Required referrals detected | 51/51 | 51/51 |
| Additional referrals | 38 | 20 |
| Escalation precision | 57.30% | 71.83% |
| Agent reviews | 6 | 24 |
| Simulated automatic replies | 5 | 5 |

## What changed

- [Triage](../backend/app/rag/triage/pipeline.py) checks surrounding symptoms such as a disappearing window or a disconnected device. Unsupported model guesses fall back to Other with limited confidence. A specialist warning can remain active even when the displayed category changes.
- [Evidence handling](../backend/app/rag/generation/pipeline.py) distinguishes missing fields and weak symptom matches from an unsupported resolution. A weak match must have verified evidence, technical compatibility, a keyword or code match and one reviewed action. It cannot supply a sendable fix.
- [Routing](../backend/app/rag/generation/decision.py) permits private clarification for eligible first-contact, low or medium priority tickets. Agent review still requires a person. Conflicts, risk signals and previous failed attempts cannot use the new shortcut. The score thresholds and automatic delivery allowlist are unchanged.
- The [agent panel](../frontend/src/pages/ResolutionAssistant.tsx) identifies the missing details and hides the score breakdown when no evidence points were awarded.

## Evaluation limits

The same synthetic labels and corpus were used in both runs. The original cases informed error analysis, so the improvement is a regression comparison. The final routing check reused the local model votes and search results from the fresh run to isolate the specialist safeguard. Eleven additional referrals still carry risk or privacy restrictions. No retrieval model was retrained.

The [separate challenge](../data/evaluation/triage/phase17.json) checks classification on 20 new synthetic messages without structured metadata. It is a small developer-authored check, independent of the original prompt list but not a blinded study. The classifier got 19 of 20 right. The miss involved a misspelled crash complaint. Broader testing on independently labeled messages remains necessary.

## Reproduce and inspect

Follow [the original benchmark commands](PHASE13.md#reproduce-locally) with both local models installed. Preserve baseline-13.json. From the repository root run

```powershell
Push-Location backend
.\.venv\Scripts\python.exe -m scripts.check_phase17
Pop-Location
.\verify.ps1
```

The comparison checks label identity, required referrals, previous risk restrictions, unsafe automatic decisions and test privacy markers. The regression suite uses local PGlite and exercises the database refusal to approve a clarification as a draft.

## Local walkthrough

Restart the API with the existing private worker setup. No new SQL migration is needed. The new triage and draft versions invalidate older assessments. Reanalyze a ticket before generating a fresh suggestion.

For a synthetic first message about late notifications, provide a product but omit the version. With no active referral and medium priority, inspect the suggested question. Select **Request more information** to write a reply. No message is sent just by viewing the question. Compare with a synthetic account compromise, which requires specialist handling. Use **RAG evaluation → Latest local report** to inspect the new report. Previously saved runs remain unchanged.
