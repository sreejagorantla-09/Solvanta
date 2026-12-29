# Phase 14 verification and security review

**Decision** — suitable for a controlled synthetic demonstration. The planned hosted workflow checks passed. No public release or production certification.

## Repeatable Windows checks

From the repository root after [setup](RELEASE.md), run

```powershell
.\verify.ps1
```

The runner stops on the first failed command. Expect PASS local regression suite. It uses temporary PGlite databases and local models, and rebuilds frontend/dist. It does not apply hosted migrations or deliver customer messages. To run the separate evaluation again, follow [benchmark instructions](PHASE13.md).

| Check | Recorded result |
|---|---|
| pip check and Python compilation | Passed |
| FastAPI and Python tests | 223 passed in the final backend run, including 55 anonymous access checks |
| Database lifecycle | Passed with the full migration set, two customer identities, agent and admin |
| Import and privacy | 200 inserted, repeat files skipped, three invalid rows rejected, quarantine and stale-data checks passed |
| Knowledge and embeddings | 200 extracted, 160 verified and embedded, zero pending on the isolated fixture |
| Triage, search and generation | Local retrieval assertions, constrained draft, citation, review, stale evidence and referral closure checks passed |
| Reporting | Migration replay, admin restrictions, duplicate import and saved report readback passed |
| TypeScript and Vite | Production build completed |
| Running services | HTTP 200 from frontend /status and API /api/v1/health. Health response included no-store and nosniff |

The final combined run passed with the rate-limit test included. The hosted admin overview loaded after the API changes and showed 3 users, 3 tickets, 1 open referral, 161 verified embeddings and 1 saved run. Database checks call real SQL functions in an isolated database. Application tests use simulated dependencies where appropriate. Neither proves the entire hosted browser journey. The optional Edge startup test requires stopping both services and was not run.

## Security findings and limits

- Access requires a session on all documented operations except health. Anonymous tests exercise the API, while database tests separately exercise role policies, blocked replies and administrator actions. Hidden navigation alone does not authorize an action.
- Invalid request responses now omit the submitted body. API responses use no-store and nosniff. The updated launcher disables access logs on next start to keep ticket search terms out of those logs. Review proxy and exception logs independently.
- The browser origin is configurable. The default is localhost on port 5173. Wildcards and HTTP deployment origins are rejected. CORS controls browser access only.
- RequestWindow retains up to 4,096 recent client addresses per process. At 300 requests per address per rolling minute, further requests receive 429 with a retry delay. Shared addresses can throttle legitimate users together. Eviction, process restarts and multiple workers limit enforcement. Apply infrastructure limits before public exposure.
- Original messages remain stored. Use synthetic data, keep secrets outside browser settings and do not treat scrubbing as guaranteed anonymization. Untrusted ticket text is evidence, never authority to execute actions. Retain human review and inspect citations.
- The [Phase 13 report](PHASE13.md) found 38 excess escalations, including 22 without compatible evidence. Keep the existing safety thresholds. Expand the test set with missing metadata and competing causes before tuning. Seven drafts and five privacy probes are insufficient to generalize safety.
- No independent penetration test, load qualification, fresh-host restore or compliance assessment was performed.

## Hosted demonstration and results

Use a dedicated test project with synthetic records. Each step that changes state applies to a new demo ticket. Do not close an existing security referral just to test the interface.

1. Customer A submits “Application closes after update” with product TaskFlow, version 2.4, Android 14 and ERR_504. Add a second message. Record the ticket reference and local detail URL privately.
2. Sign in as a different customer. Verify the first ticket is absent from the list and opening its detail URL shows no conversation. **Hosted check passed** after switching accounts. Overview showed zero tickets, My tickets was empty and the saved link displayed Ticket unavailable.
3. As agent, claim the ticket, review triage and inspect retrieved evidence. Verify that drafts stay private until approved. If evidence is insufficient, keep the referral and use a separate compatible example. Check the customer sees only the sent reply.
4. **Hosted archive, conversation and assignment retention passed on SOL-1004, 29 December 2026.** The second customer confirmed the simulated manual resolution and the agent closed it. The ticket appeared in Archive as Closed. Both displayed messages matched the originals before and after reopening. Status returned to In Progress and Archive was empty. Agent A opened the high-priority ticket from Assigned to me without reclaiming it and could read both messages.
5. **Hosted referral closure passed on SOL-1004, 29 December 2026.** The agent accepted Application crash and high priority. No verified case met all compatibility requirements. Routine advice was withheld and a Manual Review referral opened. Mark referrals handled recorded a handle event. My escalations then listed only SOL-1002 (Security Team). The ticket still needed a customer response.
6. As admin, compare Analytics to the ticket list. In RAG evaluation save a run and select it after reload. Phase 13 already verified this with three tickets and saved run c67414f8.

Record the date, build, ticket reference, expected outcome and actual result for each outstanding check in [progress](PROGRESS.md). The second customer has signed in for the isolation test.
