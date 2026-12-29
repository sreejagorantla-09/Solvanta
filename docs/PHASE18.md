# Phase 18 · Local engineering review

## Application changes

- The dashboard starts the ticket list and summary together. Each request still checks the user's session. Only the overview requests totals. These reads can reflect slightly different instants if another user changes a ticket.
- Account screens load on demand. The build checks for unused TypeScript imports, variables and parameters. Removed the unused SVG renderer, a duplicate CSS import and an unused icon.
- The portal uses the registered route for role checks, including mixed-case paths and trailing slashes. Missing Supabase configuration leads to the sign-in page. The API remains responsible for authorization.
- An unexpected identity or profile response shape now produces a generic service error. A profile owned by someone else is denied. Neither response grants access.
- Reviewed local model initialization. The embedding provider and triage model cache their loaded instances. Draft generation shares the model lock with classification. No changes to thresholds or model weights were needed.

## Local verification

Run [verify.ps1](../verify.ps1) from the project root. The Python suite covers anonymous API requests, role checks, validation, privacy, instruction conflicts, triage and decision rules. Integration tests apply the migrations to temporary PGlite databases and exercise customer isolation, agent actions, administrator permissions, evidence withdrawal and clarification.

The [portal test](../frontend/tests/portals.mjs) checks row-level security and anonymous read/write grants for all 21 public tables created by the migrations. This does not inspect the hosted Supabase project's actual grants or any later manual changes.

The [browser test](../backend/tests/browser_check.py) starts temporary local servers and uses signed-out browser profiles. Chrome verified the landing page, registration, sign-in, retired status URL and authentication redirects for the desk and admin status pages. Signed-in browser sessions were not retested against the hosted database.

Use [the Phase 17 comparison](../backend/scripts/check_phase17.py) to check saved benchmark labels and routing decisions and rerun the separate triage challenge. The original 100-case comparison remains a synthetic evaluation.

## Dependencies and limits

The npm registry audit reported zero advisories. PyPI version checks covered 81 of 82 installed Python distributions. Upgraded pip from 25.0.1 to 26.3.1 in the project virtual environment and checked the new release. The separately distributed spaCy English model was unavailable in the PyPI advisory check. Its installation metadata and the llama-cpp-python wheel metadata matched the URLs and SHA-256 values in the dependency files.

These are point-in-time checks. Recheck dependencies after updates. Browser tests and database fixtures cannot establish production security, load capacity or real-world AI accuracy. Use synthetic tickets for demonstrations.
