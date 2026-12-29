# Early development walkthroughs

These exercises cover the first migrations. For a fresh installation, use the [current setup guide](RELEASE.md). Run commands from the repository root.

## Phase 2 · Accounts

Follow [hosted setup](DATABASE.md) before live registration. Use the following commands from the project root in separate PowerShell windows. The launcher maps only the two public Supabase settings into backend environment variables.

```powershell
.\backend\start.ps1
```

```powershell
npm.cmd --prefix frontend run dev
```

Open http://localhost:5173/register or http://localhost:5173/login. Without Supabase settings, account submission is disabled. System status requires an administrator.

Run the Phase 1 verification commands above, now expecting 12 pytest passes. Also run `node frontend/tests/database.mjs` at the project root. PGlite runs the migration against temporary PostgreSQL with simulated auth identities. No hosted data is touched.

## Phase 3 · Ticket desk

After Phase 2, run [the new migration](../supabase/migrations/20261227000100_ticket_management.sql) once in the SQL Editor of your Solvanta project as project owner. Keep the foundation migration in place. If a function is missing, check the migration result and schema cache before retrying.

Use the Phase 2 launch commands. Sign in at http://localhost:5173/login and choose Open ticket dashboard or visit http://localhost:5173/desk. Use fictional complaints only during development.

1. Create a ticket as a customer. Check that refreshing keeps the SOL reference and first message.
2. In another browser profile use a separate verified test agent account provisioned by the project owner as documented in docs/DATABASE.md. Claim the reference in Unassigned. Verify another agent cannot open it.
3. Send guidance and set awaiting customer. Refresh the customer page and reply. Verify the ticket returns to in progress.
4. Ask for confirmation again. Confirm resolution as customer, close as agent, then archive as customer. Reopen from Archive. Verify the conversation is retained.
5. Check a different customer cannot open the URL. No customer should promote themselves. Do not share session tokens.

Run from the repository root in PowerShell.

```powershell
node frontend/tests/database.mjs
npm.cmd --prefix frontend run build
Push-Location backend
.\.venv\Scripts\python.exe -m pytest -q -W error
Pop-Location
```

The database check runs both migrations in temporary PostgreSQL. API unit tests simulate identity and database operations. Neither replaces the hosted walkthrough. The API contract is available at http://localhost:8000/docs under Tickets.

## Phase 4 · Historical imports

1. After Phase 3, apply [the new SQL migration](../supabase/migrations/20261228000100_historical_ingestion.sql) once in the hosted project SQL Editor. The public key cannot run migrations. PGRST202 means the API has no matching function in its schema cache. Check the migration result and reload the cache if needed.
2. Use a separate third verified test account. Keep the customer and agent accounts unchanged. Check the new account's email and UUID in Supabase Authentication. The project owner can grant the admin role with the guarded query in [Database](DATABASE.md).
3. Start both servers as in Phase 2. Sign in with the admin account and open http://localhost:5173/admin. Select [the JSON fixture](../data/synthetic/historical_tickets.json), validate, then import. Only synthetic files should be used. An existing source ID with changed contents replaces that thread.
4. Validate and import [the equivalent CSV](../data/synthetic/historical_tickets.csv). On a fresh project expect 200 inserts then 200 skips. Review the history and try invalid_tickets.json to inspect three errors. Summary counts should stay at 200 tickets, 1,410 messages and 160 marked verified by source. Check customer and agent accounts cannot use /admin.

PowerShell from the project root with the existing dependencies installed

```powershell
backend\.venv\Scripts\python.exe backend\scripts\generate_synthetic_data.py
node frontend/tests/database.mjs
node frontend/tests/ingestion.mjs
npm.cmd --prefix frontend run build
Push-Location backend
.\.venv\Scripts\python.exe -m pytest -q -W error
Pop-Location
```

The first command regenerates the fixtures. The database tests run in temporary PGlite and use no live accounts. See [format and limits](../data/synthetic/README.md).

## Phase 5 · Privacy Center

See [privacy setup, limitations and troubleshooting](PRIVACY.md). Start with the fictional examples. The administrator preview does not save the text. Processing database records requires the new migration, an admin account and a private server-only worker credential. No model API key is needed.

From the repository root after installing the locked Python dependencies and npm packages

```powershell
Push-Location backend
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pytest -q -W error
.\.venv\Scripts\python.exe -m scripts.evaluate_privacy
Pop-Location
node frontend/tests/ingestion.mjs
npm.cmd --prefix frontend run build
```
