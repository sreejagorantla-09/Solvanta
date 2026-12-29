# Phase 10 · Evidence-grounded drafts

Apply [the generation migration](../supabase/migrations/20270103000100_generation.sql) once after Phase 9 in the Supabase SQL Editor. Keep the Phase 9 worker configuration and local models. Restart FastAPI with backend/start-privacy.ps1 if the suggestions route has not loaded.

## Agent walkthrough

1. Open an assigned, active ticket. Run Ticket triage on the latest conversation and review any uncertainty. Refresh the AI Resolution Assistant.
2. Select **Generate AI suggestion**. For SOL-1001, expect the assistant to withhold advice if the available crash case belongs to another product. An error code alone cannot establish compatibility.
3. For a positive synthetic check, submit a separate customer ticket titled “Crash at startup” with “ConnectHub 2.4 on Android 14 closes at launch ERR_504”. Set product ConnectHub, version 2.4, operating system Android 14 and error ERR_504. Claim it as the agent and check the Application crash assessment.
4. Inspect HIST-0048 and the customer's confirmation before using **Copy to reply**. The action should be to install the approved 2.4.1 patch. This is fictional demo advice. Leave the reply unsent during testing.

## How it works

GET and POST at `/api/v1/tickets/{target}/suggestions` read and generate private assessments. The server uses the assigned agent session and worker header. It checks escalation, current triage and conversation safety, then scrubs the inputs locally. The Phase 8 search ranks verified cases. A draft requires matching technical details, any supplied error code, a semantic score of at least 0.50 and keyword or exact evidence. Conflicting eligible actions, an unsupported step or missing confirmation prevent drafting.

The local Qwen model selects between two English wordings containing one reviewed action. The server validates the citation, step and wording and supplies the summary, explanation, limitations, uncertainty and next action. GENERATION_PROVIDER=template selects deterministic wording. Model runtime failures can also trigger that fallback. The same evidence checks apply. New action types require explicit vocabulary review. Pattern checks can miss paraphrases.

The database saves the assessment, ranked matches and audit event together. Changes to the conversation, triage or eligible catalogue can invalidate earlier drafts, including changes to unrelated cases. The UI checks freshness before copying and again before submitting a copied reply. Submission remains a separate manual request, so concurrent changes after the final check are possible. Generating never sends a message or changes ticket status.
