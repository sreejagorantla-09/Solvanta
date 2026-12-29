# Phase 12 · Solvanta portals

Apply [the portal migration](../supabase/migrations/20270105000100_portals.sql) once in the Supabase SQL Editor, after the Phase 11 migration. It adds the portal_admin function. It does not change any existing role. The new admin overview and user directory need the migration. No service key is required in React.

## Routes and data flow

- frontend/src/main.tsx maps public pages, the desk and staff tools with React Router. The landing page includes a labeled example. The health check moved to /status. Sign-in and registration use /login and /register. Account details and sign-out are available at /account.
- frontend/src/Portal.tsx checks auth/me before rendering the workspace. A verified customer or agent goes to /desk and an administrator goes to /admin. Navigation reopens the requested page so existing links and browser history remain usable. At narrow widths the menu button opens the navigation.
- frontend/src/pages/Desk.tsx provides ticket search, filters and lists. A SOL reference or number matches the reference exactly. Other text searches the subject. FastAPI passes the filters to PostgREST under the caller's session. Existing row policies restrict the results. In the resolved view the status is resolved. Closed tickets remain available through the main list.
- frontend/src/pages/Administration.tsx connects /admin, /admin/users, /admin/analytics and /admin/evaluation to backend/app/api/portals.py. Historical imports moved to /admin/imports. Privacy, knowledge, embeddings and retrieval keep their URLs.
- FastAPI and the database both require an administrator for portal_admin. The admin directory searches names, emails and IDs and shows 20 records per page. Confirming a change updates a customer or agent only if the original role and timestamp still match. Self changes, admin changes and active ticket relationships are blocked. Prior ownership does not transfer. A changed user may lose access to past tickets under their old role. Review the latest 30 changes in the directory. Use a dedicated test account for any live role tests.
- Dashboard figures come from database records and include synthetic examples. Stored embedding counts can differ from the model-specific readiness checks in Embedding Center. Evaluation shows stored run count and last run time. Phase 13 covers detailed analytics and experiments.

## Windows checks

From the project root, with the existing Python environment, local models and Supabase configuration, use separate PowerShell terminals for the servers if stopped. The backend prompts for the worker UUID privately.

```powershell
.\backend\start-privacy.ps1
```

```powershell
Set-Location frontend
npm.cmd ci
npm.cmd run dev
```

Dependencies are already installed in this workspace. Run the tests from the project root.

```powershell
Push-Location backend
.\.venv\Scripts\python.exe -m pytest --capture=sys -q -W error
Pop-Location
Push-Location frontend
npm.cmd run build
node tests/portals.mjs
Pop-Location
```

Expected results are passing backend tests, a Vite build and a PASS line for migrations and permissions. The database test uses temporary PGlite records. No hosted accounts are changed.

## Verification

The build passed, 154 backend tests passed and the separate migration test passed. The signed-in agent dashboard showed three tickets. Mobile search at 390 pixels returned only SOL-1003. The agent could not open the admin directory. Hosted admin totals, directory search and role filtering passed. The customer dashboard showed two active tickets and one resolved. SOL-1003 retained the agent reply and reopen option. No live roles or ticket states were changed.

After migration, use an admin account to compare the overview against the processing tools, open User management and search without changing roles. Use a customer account to check ticket isolation, submission, history and the mobile menu. Do not send messages or change roles merely to verify navigation.
