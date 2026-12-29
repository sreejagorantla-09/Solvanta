# Planned retrieval and generation

Historical conversations → privacy checks → verified records → embeddings and search.

Live tickets → privacy checks → triage → retrieval → grounded draft → evidence and safety decision → feedback.

No ticket data or external AI calls are part of Phase 1.

## Phase 3 inputs

A conversation consists of the initial message and ordered replies. The ticket description repeats the opening message. Future extraction should avoid counting it twice. No indexing or external model calls occur in Phase 3. A closed ticket alone does not establish a verified knowledge record.

## Phase 4 · Historical intake

The generator builds fictional conversations with failed attempts, ambiguous symptoms, repeated codes and synthetic identifiers. The parsers group CSV rows and accept nested JSON. Pydantic orders messages by sequence, standardizes times to UTC and rejects inconsistent evidence. Codes are uppercased, sorted and deduplicated.

PostgreSQL hashes the normalized JSONB representation using SHA-256. The same source ID and fingerprint skip all message writes. A changed fingerprint replaces the thread in one transaction and marks existing knowledge unverified. The logical message identity is source ID plus sequence number. Database message UUIDs change on replacement. A failed database write rolls back the entire batch.

These source labels are untrusted. Do not index raw messages or treat source_verified as permission to serve a solution. No embeddings, sanitization or external model calls occur here.

## Phase 5 · De-identification

Historical and live ingestion keep originals private. The admin schedules processing separately. The worker checks details plus all messages. It never forwards raw content to a model API. The next phase must require fresh source fingerprints, current policy, passed outputs and a complete thread. Missing, quarantined or failed output blocks external processing. A privacy pass alone says nothing about solution verification. See PRIVACY.md.

## Phase 6 · Thread-aware extraction

Run supabase/migrations/20261230000100_knowledge.sql once in the same Supabase project after Phase 5. Keep the privacy worker running. Sign in as admin and open /admin/knowledge. Extract knowledge, review both verification filters and expand a row to inspect evidence. Repeat extraction to check that zero records are saved.

The Knowledge Center requests batches of up to 20 tickets through backend/app/api/knowledge.py. The database function solvanta_private.threads requires current fingerprints and a passed result for the details and every message. Only sanitized text and controlled metadata reach the extractor. Each message forms a section. The extractor in backend/app/services/knowledge.py orders sections by sequence number and carries evidence across the complete conversation. It stores the opening complaint as symptoms and the sanitized subject as issue. Phase 5 details with unexpected line counts use the customer opening as a fallback and omit ambiguous fields.

An agent suggestion is a hypothesis. An explicit cause statement can populate root_cause. Verification requires a resolved, source-verified ticket, a recognized agent instruction and a matching final customer confirmation. The provenance map links claims to message IDs. The ticket UUID links metadata to the original import. These local English rules may miss paraphrases or misinterpret ambiguous advice. Review evidence before relying on a result.

The database checks the revision again before saving. One row per ticket is updated in place. The list and evidence routes exclude stale rows. Future retrieval must apply the same current revision and extractor checks as well as the verified flag. Extraction is manual. No external model or embedding service is used.

## Phase 7 · Embeddings

See [Embedding Center](EMBEDDINGS.md) for the local model, vector storage, privacy checks and freshness rules.

## Phase 8 · Hybrid search

See [Retrieval Lab](RETRIEVAL.md) for the search methods, compatibility rules, staff access and Windows checks.

## Phase 10 · Generation

[Agent-only drafts](GENERATION.md) use current triage, ranked matches and confirmed source messages. The agent decides whether to send a reply.
