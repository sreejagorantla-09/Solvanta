# Phase 11 · Resolution decisions

Run [20270104000100_resolution.sql](../supabase/migrations/20270104000100_resolution.sql) once after Phase 10. The script wraps the existing ticket and suggestion functions and restricts the original functions to the database owner. It preserves earlier conversations. A Phase 10 draft needs regeneration before an agent can approve it.

## Agent walkthrough

Open SOL-1003 in Assigned to me and select Regenerate. Expect human review even with a strong score. Installing a patch is outside the automatic action list. Check HIST-0048 before considering a send. Generating alone does not send with the default configuration.

* Approve and send uses the stored reply. Edit in reply box sends only after approval. Rejection records the decision without sending anything.
* Choose Manual resolution or Request more information in Message type to send an agent-written message. These and approved replies move the case to Awaiting Customer.
* Escalate records a referral. My escalations shows active referrals on your assigned tickets. Mark referrals handled clears open referrals for that ticket. It does not clear the underlying risk assessment or transfer ownership to another team.
* A customer can confirm or request more help and add a comment. A negative answer returns the ticket to In Progress. Agents retain Verify resolution, Close and Reopen. Generating an answer never resolves a ticket.
* A confirmed supported answer can become a sanitized historical case after agent review. Review the summary before approving. Free-form feedback stays out of retrieval. Administration must run the usual privacy, extraction and embedding jobs before search can find the new case. Promotion stores a normalized opening, instruction and confirmation linked to the original outcome. Reopening withdraws verification. Previously escalated or reopened cases and arbitrary edits are excluded.

## Code and data flow

1. backend/app/api/suggestions.py runs retrieval and generation. backend/app/rag/generation/decision.py checks risk, technical compatibility, the cited action and evidence. Only drafts that passed Phase 10 confirmation and conflict checks are scored.
2. Provisional points include relevance (10 at 0.50 cosine, 15 at 0.60, 20 at 0.75), exact code (15), product (15), version (10), system (10), verification (15), grounding (10) and consistency (5). This is a rule-based score, not a probability. Below 65 routes to escalation. From 65 an agent can review. From 90 an answer may qualify for automatic delivery. Hard checks can stop scoring entirely. Incomplete triage goes to review. Sensitive, conflicting or unsupported cases go to escalation. Calibration remains for Phase 13.
3. The resolution_job database function checks the assigned agent and private worker. It locks the ticket, checks the current suggestion and writes decisions, events, messages and audit records in one transaction. ticket_command links feedback to the latest matching delivered resolution.
4. frontend/src/pages/ResolutionAssistant.tsx displays evidence and decisions. Thread.tsx handles edits and feedback. ResolutionOutcome.tsx shows the reviewable candidate returned by publication().

## Automatic delivery

Off by default. The backend requires both SOLVANTA_AUTO_SEND set to true and SOLVANTA_AUTO_ACTIONS containing exact approved phrases separated by a vertical bar. Only the four local LOW_RISK entries are eligible. The automatic path runs when an agent requests generation on a first-contact assigned ticket. It requires strong low/medium triage without a review flag, an eligible category, an error code and a constrained model draft. It sends a ticket message only. It cannot execute the troubleshooting action. Keep it off for hosted testing. Synthetic cases and pattern checks cannot establish production safety.

## Windows PowerShell

From the Solvanta root, start the servers in separate terminals only if needed. Enter the worker UUID only at the hidden local prompt.

```powershell
.\backend\start-privacy.ps1
```

```powershell
Set-Location frontend
npm.cmd run dev
```

Run local checks from the project root with installed models.

```powershell
Push-Location backend
.\.venv\Scripts\python.exe -m pytest --capture=sys -q -W error
Pop-Location
Push-Location frontend
npm.cmd run build
node tests/ingestion.mjs --embeddings --generation
Pop-Location
```

Expect passing Python tests, a production build and PASS lines from temporary PostgreSQL. The integration test uses local Qwen for the crash draft and a seeded decision for the low-risk automatic delivery transaction. It does not contact hosted customers.
