# Phase 7 · Embedding Center

## Hosted setup

Run only supabase/migrations/20261231000100_embeddings.sql once in the project's Supabase SQL Editor after Phase 6. It enables vector and adds restricted storage, batch history and a worker function. Keep the Phase 5 worker running. No new credentials are needed.

Open http://localhost:5173/admin/embeddings as admin. Refresh, then generate. Keep the page open. Pause stops after the current batch. If interrupted, refresh and generate again. Only missing or stale records are processed. The expected demo totals are 160 eligible, 160 embedded, 0 pending and 40 excluded. A second generation should save zero. Compare examples runs independently of hosted vector storage.

## Windows setup and tests

For a fresh installation with the existing Python 3.12 virtual environment, run from the repository root in PowerShell.

```powershell
backend\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
backend\.venv\Scripts\python.exe backend/app/rag/embeddings/model.py
Push-Location frontend
npm.cmd ci
Pop-Location
```

The installer checks the pinned model and tokenizer and skips valid files. The local model directory is ignored by Git. To restart the API and frontend, use separate PowerShell terminals from the root.

```powershell
.\backend\start-privacy.ps1
```

```powershell
Set-Location frontend
npm.cmd run dev
```

Offline checks after installation use the local database emulator and synthetic data.

```powershell
Push-Location backend
.\.venv\Scripts\python.exe -m pytest --capture=sys -q -W error
Pop-Location
Push-Location frontend
node tests/ingestion.mjs --embeddings
npm.cmd run build
Pop-Location
```

On Windows, pyreadline3 can report an invalid console handle on shutdown when pytest redirects file descriptors. The capture option above captures Python streams instead.

## Data flow

1. The admin page calls the FastAPI routes in backend/app/api/embeddings.py. The database also requires the existing private worker credential.
2. The private embedding_inputs function joins current passed historical threads and verified knowledge. It builds issue, symptoms and technical context. Resolutions and evidence stay linked through the knowledge ID. Raw messages never enter this projection. This relies on Phase 5 detection, which can miss sensitive content. Continue to use synthetic data.
3. The next operation selects up to 16 missing or outdated inputs. make_batch calls provider.embed. The default local MiniLM model runs with ONNX Runtime on CPU. It pools token states excluding padding and normalizes each vector. Longer texts use consecutive 254-token sections plus boundary tokens. Their sums combine before normalization.
4. Save rechecks eligibility, source revision and input fingerprint. One vector per knowledge ID is stored, with model and revision. The old vector may remain physically present after invalidation. Future retrieval must join current eligible inputs and match source, hash, model and revision. Use the same provider and normalization for incoming sanitized queries.
5. Processing failures leave items pending. Model failures are recorded in batch history. A transport error can leave the last save uncertain. Refresh before retrying. Summary bytes cover eligible vector values only.

## Configuration and scale

The default EMBEDDING_PROVIDER is local. No API key or external inference service is needed. Optional loopback mode accepts an operator-controlled, OpenAI-compatible local server with 384-dimensional outputs. Set EMBEDDING_PROVIDER to loopback, EMBEDDING_URL to http://127.0.0.1:PORT/v1/embeddings, and specify EMBEDDING_MODEL and EMBEDDING_REVISION. Use a local server that does not relay or log inputs. Responses must identify the configured model and return ordered indices. The client bounds retries for rate limiting and temporary service errors. This optional path was tested with a mock. Changing dimensions requires a migration.

For this small corpus use exact comparison. The primary key supports the eligibility join. The optional supabase/optional/knowledge_hnsw.sql adds a cosine HNSW index for larger deployments. Measure latency and recall against exact comparison before enabling it. Search implementation belongs to Phase 8.
