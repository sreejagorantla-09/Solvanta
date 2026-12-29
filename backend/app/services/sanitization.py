from fastapi import HTTPException
from fastapi.concurrency import run_in_threadpool

from app.rag.sanitization.pipeline import LOCK, engines, sanitize


def ready():
    try:
        with LOCK:
            engines()
    except Exception:
        raise HTTPException(503, "Local privacy model unavailable. Processing is blocked.") from None


def batch(rows):
    return [dict(kind=row["kind"], source_id=row["source_id"], **sanitize(row["body"])) for row in rows]


async def process(store, job):
    await run_in_threadpool(ready)
    rows = await store.call("next", job=str(job))
    if not rows:
        return await store.call("read", job=str(job))
    results = await run_in_threadpool(batch, rows)
    return await store.call("save", job=str(job), batch=results)
