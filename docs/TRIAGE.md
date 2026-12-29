# Phase 9 · Live ticket triage

## Hosted setup

Run supabase/migrations/20270102000100_triage.sql once after Phase 8 in the existing project. The migration adds protected assessment history, a private input view and two functions. It does not reassign tickets, send responses or backfill past tickets. Keep the existing privacy worker and Vite running.

Sign in as the assigned agent. Open SOL-1001 and choose Analyze ticket under Ticket details. Inspect the technical details, queue, evidence and model vote. If processing has just started, use Refresh triage. Reanalyze creates another assessment. Accept triage applies the proposed category and priority. Override allows an agent to enter a correction. Both write a review entry and reload the ticket. Save an unfinished reply separately before reviewing.

For a fresh synthetic test, submit a customer ticket through the application. The unassigned agent queue should show a routing suggestion after processing. Claim it to see the assessment. Use a separate fictional unauthorized transaction to test the escalation flag. Do not enter real personal data.

## How it works

1. backend/app/api/tickets.py commits the ticket or customer reply first. FastAPI schedules automatic processing with the signed-in user's token. This is a best-effort in-process task. A server restart, expired token, missing migration or worker can interrupt it. A missing assessment stays visible as awaiting triage. The assigned agent can run it again. Direct SQL inserts bypass FastAPI.
2. backend/app/api/triage.py reads only this customer's ticket through the worker-guarded function. Subject, customer turns and technical fields are checked locally. Raw text stays outside the language model. The Phase 5 sanitizer runs in memory, independently of the bulk Privacy Center. Risk rules can still flag blocked inputs. A privacy failure or oversized thread requires manual review.
3. backend/app/rag/triage/pipeline.py checks the complete complaint for explicit danger signals and instruction conflicts. These bypass inference. Otherwise classifier.py uses a pinned Qwen2.5 0.5B Instruct Q4_K_M file through llama.cpp on CPU. The model sees up to 900 sanitized characters, split between the beginning and end of longer complaints. The core problem is the sanitized subject. Product and other structured fields come from the form, with version, OS and error-code extraction where missing.
4. The model votes on category and severity only. A grammar limits generated JSON and Pydantic rejects unexpected values and fields. Rules take precedence. No model-generated free text is executed. An invalid response, context overflow or missing model falls back to local rules and human review. Strong, Mixed and Limited are provisional descriptions of agreement, not probabilities.
5. The database rechecks the customer evidence fingerprint and prior assessment ID before saving. The unassigned queue shows routing labels and suggested priority without disclosing text. Risk cases create an internal escalation entry, deduplicated by open ticket and queue. No external notification is sent. A queue is a logical support destination, not an automatic change of agent.
6. frontend/src/pages/TriagePanel.tsx displays assessments only for the assigned agent. The triage review API prevents downgrading an escalated decision. Existing manual ticket editing remains available and does not dismiss escalation records. A new customer message invalidates the current assessment. Review history remains accessible. Auto-response logic belongs to later phases.

## Reproducing on Windows

The current project already has the model and inference runtime. On a fresh Windows x64 Python 3.12 installation after earlier phases, run these commands from the repository root.

```powershell
backend\.venv\Scripts\python.exe -m pip install -r backend/requirements-triage.txt
backend\.venv\Scripts\python.exe backend/app/rag/triage/model.py
```

The download checks the pinned SHA-256 before loading. No model API key is used. Set TRIAGE_PROVIDER to rules before starting FastAPI to disable language-model inference. The default is local. Start the backend with .\backend\start-privacy.ps1 and the frontend in another PowerShell window with npm.cmd run dev from frontend.

```powershell
Push-Location backend
.\.venv\Scripts\python.exe -m pytest --capture=sys -q -W error
.\.venv\Scripts\python.exe -m scripts.evaluate_triage
.\.venv\Scripts\python.exe -m scripts.evaluate_triage --check
Pop-Location
Push-Location frontend
npm.cmd run build
node tests/ingestion.mjs --triage
Pop-Location
```

The context-size warning refers to a deliberate 1,024-token limit for this low-memory computer. Compare the number of model votes against zero to distinguish actual inference from a rules-only run. Evaluation uses fictional data and does not write to Supabase.
