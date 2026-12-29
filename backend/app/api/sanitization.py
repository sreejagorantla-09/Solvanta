from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.rag.sanitization.pipeline import sanitize
from app.repositories.sanitization import PrivacyStore
from app.schemas.sanitization import Preview, Run, Sample, Summary
from app.services.auth import require_admin
from app.services.sanitization import process, ready


def private(response: Response):
    response.headers["Cache-Control"] = "no-store"


router = APIRouter(prefix="/admin/privacy", tags=["Privacy"],
                   dependencies=[Depends(require_admin), Depends(private)])


def repository(credentials: HTTPAuthorizationCredentials = Depends(HTTPBearer())):
    return PrivacyStore(credentials.credentials)


Store = Annotated[PrivacyStore, Depends(repository)]
Page = Annotated[int, Query(ge=1, le=100000)]


@router.post("/preview", openapi_extra={"requestBody":{"required":True, "content":{
    "text/plain":{"schema":{"type":"string","maxLength":4000}}}}})
async def preview(request: Request) -> Preview:
    # Never reflect rejected input in a validation error.
    raw = bytearray()
    async for chunk in request.stream():
        if len(raw)+len(chunk)>16000:
            raise HTTPException(413,"Preview exceeds the size limit.")
        raw.extend(chunk)
    try:
        text = raw.decode()
    except UnicodeError:
        raise HTTPException(422,"Use UTF-8 text.") from None
    if not text.strip() or len(text)>4000:
        raise HTTPException(422,"Use 1 to 4000 characters.")
    await run_in_threadpool(ready)
    return await run_in_threadpool(sanitize,text)


@router.post("/runs",status_code=201)
async def start(scope: Literal["historical","live"],store: Store) -> Run:
    await run_in_threadpool(ready)
    return await store.call("start",selection=scope)


@router.post("/runs/{job}/process")
async def step(job: UUID,store: Store) -> Run:
    return await process(store,job)


@router.get("/runs")
async def runs(store: Store,page: Page=1) -> list[Run]:
    return await store.call("list",page_no=page)


@router.get("/runs/{job}")
async def detail(job: UUID,store: Store) -> Run:
    return await store.call("read",job=str(job))


@router.get("/summary")
async def summary(store: Store) -> Summary:
    return await store.call("summary")


@router.get("/quarantine")
async def quarantine(store: Store,page: Page=1) -> list[Sample]:
    return await store.call("quarantine",page_no=page)


@router.get("/samples")
async def samples(store: Store,page: Page=1) -> list[Sample]:
    return await store.call("samples",page_no=page)
