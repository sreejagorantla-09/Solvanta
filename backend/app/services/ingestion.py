from fastapi import HTTPException, Request
from fastapi.concurrency import run_in_threadpool

from app.rag.ingestion.pipeline import prepare

MAX_BYTES = 2 * 1024 * 1024


async def read_upload(request: Request):
    media = request.headers.get("content-type", "").split(";")[0].strip().lower()
    fmt = {"application/json":"json", "text/csv":"csv"}.get(media)
    if not fmt:
        raise HTTPException(415, "Upload JSON or CSV.")
    raw = bytearray()
    async for chunk in request.stream():
        if len(raw)+len(chunk) > MAX_BYTES:
            raise HTTPException(413, "File exceeds 2 MiB.")
        raw.extend(chunk)
    preview, records = await run_in_threadpool(prepare, bytes(raw), fmt)
    return fmt, preview, records
