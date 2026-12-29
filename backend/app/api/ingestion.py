from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.repositories.ingestion import Imports
from app.schemas.ingestion import Issue, Preview, Run, Summary
from app.services.auth import require_admin
from app.services.ingestion import read_upload

router = APIRouter(prefix="/admin/ingestion", tags=["Historical imports"],
                   dependencies=[Depends(require_admin)])
upload = {"requestBody": {"required": True, "content": {
    "application/json": {"schema":{"type":"array","items":{"type":"object"}}},
    "text/csv": {"schema":{"type":"string"}},
}}}


def repository(credentials: HTTPAuthorizationCredentials = Depends(HTTPBearer())):
    return Imports(credentials.credentials)


Store = Annotated[Imports, Depends(repository)]


def window(page: int = Query(1, ge=1, le=100000), limit: int = Query(20, ge=1, le=100)):
    return {"offset":(page-1)*limit, "limit":limit}


@router.post("/validate", openapi_extra=upload)
async def validate(request: Request) -> Preview:
    _, preview, _ = await read_upload(request)
    return preview


@router.post("/import", status_code=201, openapi_extra=upload)
async def ingest(request: Request, store: Store) -> Run:
    fmt, preview, records = await read_upload(request)
    return await store.save(fmt, records, preview)


@router.get("/summary")
async def summary(store: Store) -> Summary:
    return await store.fetch("rpc/ingestion_summary", payload={})


@router.get("/runs")
async def runs(store: Store, paging: dict = Depends(window)) -> list[Run]:
    return await store.runs(**paging)


@router.get("/runs/{run_id}")
async def detail(run_id: UUID, store: Store) -> Run:
    return await store.one(run_id)


@router.get("/runs/{run_id}/errors")
async def errors(run_id: UUID, store: Store, paging: dict = Depends(window)) -> list[Issue]:
    await store.one(run_id)
    return await store.fetch("ingestion_errors", {
        **paging, "run_id":f"eq.{run_id}", "select":"position,reason", "order":"position",
    })
