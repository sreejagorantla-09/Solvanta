import json
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.concurrency import run_in_threadpool
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.api.sanitization import private
from app.rag.embeddings.model import DIM
from app.rag.embeddings.provider import MiniLM, configured, embed, preview
from app.repositories.sanitization import PrivacyStore
from app.services.auth import require_admin
from app.services.knowledge import VERSION

router = APIRouter(prefix="/admin/embeddings", tags=["Embeddings"],
                   dependencies=[Depends(require_admin), Depends(private)])


class EmbeddingStore(PrivacyStore):
    rpc = "embedding_job"

    async def job(self, action, **kwargs):
        return await self.call(action, engine=VERSION, model=self.provider.name,
                               revision_tag=self.provider.revision, **kwargs)


def repository(credentials: HTTPAuthorizationCredentials = Depends(HTTPBearer())):
    store = EmbeddingStore(credentials.credentials)
    try:
        store.provider = configured()
    except ValueError:
        raise HTTPException(503, "Check embedding provider settings.") from None
    return store


Store = Annotated[EmbeddingStore, Depends(repository)]


@router.get("/summary")
async def summary(store: Store):
    return {**await store.job("summary"), "model": store.provider.name, "revision": store.provider.revision,
            "provider": "Local CPU" if store.provider is MiniLM else "Local API",
            "dimensions": DIM}


@router.get("/runs")
async def runs(store: Store):
    return await store.job("runs")


def make_batch(rows, provider=None):
    vectors = embed([r["input_text"] for r in rows], provider)
    return [dict(knowledge_id=r["knowledge_id"], source_revision=r["source_revision"],
                 input_hash=r["input_hash"], embedding=json.dumps(v.tolist(), allow_nan=False))
            for r, v in zip(rows, vectors, strict=True)]


@router.post("/process")
async def process(store: Store):
    rows = await store.job("next")
    if not rows:
        return {"saved": 0, "done": True}
    try:
        batch = await run_in_threadpool(make_batch, rows, store.provider)
    except Exception:
        await store.job("failure", failures=len(rows))
        raise HTTPException(503, "Embedding failed. Check the local model installation and retry.") from None
    saved = await store.job("save", batch=batch)
    if saved != len(batch):
        raise HTTPException(409, "Records changed during processing. Refresh and resume.")
    return {"saved": saved, "done": False}


@router.post("/preview")
async def compare():
    # Fixed fictional sentences keep arbitrary raw text out of the model.
    try:
        return await run_in_threadpool(preview)
    except Exception:
        raise HTTPException(503, "Local model unavailable. Check the MiniLM installation.") from None
