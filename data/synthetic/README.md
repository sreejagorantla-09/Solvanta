# Fictional historical support data

All people, cases, identifiers, products and remedies here are demonstration material. Never follow these messages as real troubleshooting instructions. Use synthetic data only until the privacy pipeline is ready.

Run `backend\.venv\Scripts\python.exe backend\scripts\generate_synthetic_data.py` from the repository root. This replaces the three generated fixtures. Fixed seeds and source timestamps make regeneration reproducible.

- historical_tickets.json contains an array of 200 tickets.
- historical_tickets.csv represents those same 200 tickets in 1,410 message rows. Repeat identical ticket fields on every row. Use true or false for is_verified, pipe-separated error_codes, and an empty verification_sequence for unverified cases.
- invalid_tickets.json contains three rejected examples (empty product, missing conversation, invalid status).

Use UTF-8. Each source_ticket_id identifies a complete replacement conversation, not an incremental message. Preserve case in IDs. CSV groups by ID in first appearance order. JSON rejects all repeated IDs in a file. Record numbers refer to grouped tickets, not CSV line numbers.

Required metadata includes source_ticket_id, subject, product, category, priority, status, is_verified. Optional product_version, operating_system and subtype default to empty strings. error_codes defaults to an empty array. Messages have sequence_no starting at 1, speaker (customer or agent), timestamp with time zone, and body. The sequence must be continuous and chronological.

Valid statuses are resolved, reopened and unresolved. A verified claim requires resolved status and verification_sequence identifying the last customer message after an agent reply. This is a structural check, not a semantic judgment. Source labels do not authorize publication. Of 200 cases, 160 carry this claim, 10 are resolved without it, 20 are unresolved and 10 reopened. Compatibility is an Other subtype.

Limits per request are 2 MiB, 500 tickets and 10,000 CSV rows. Each conversation supports 100 messages up to 10,000 characters each and 256,000 serialized bytes. File syntax errors reject the entire upload. Record errors skip only affected tickets. The fixtures share templates and must not serve as the held-out evaluation set.
