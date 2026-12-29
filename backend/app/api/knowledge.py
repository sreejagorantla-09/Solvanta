from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.api.sanitization import private
from app.repositories.sanitization import PrivacyStore
from app.services.auth import require_admin
from app.services.knowledge import VERSION, extract

router = APIRouter(prefix="/admin/knowledge", tags=["Knowledge"],
                   dependencies=[Depends(require_admin), Depends(private)])


class KnowledgeStore(PrivacyStore):
    rpc = "knowledge_job"


def repository(credentials: HTTPAuthorizationCredentials = Depends(HTTPBearer())):
    return KnowledgeStore(credentials.credentials)


Store = Annotated[KnowledgeStore, Depends(repository)]


@router.get("/records")
async def records(store: Store, page: Annotated[int, Query(ge=1, le=100000)] = 1,
                  status: Literal["all", "verified", "unverified"] = "all"):
    return await store.call("list", engine=VERSION, page_no=page, filter_by=status)


@router.get("/records/{ticket}")
async def evidence(ticket: UUID, store: Store):
    messages = await store.call("evidence", engine=VERSION, ticket=str(ticket))
    if not messages:
        raise HTTPException(404, "Record unavailable or outdated. Refresh the list.")
    return messages


@router.post("/process")
async def process(store: Store):
    rows = await store.call("next", engine=VERSION)
    if not rows:
        return {"saved": 0, "done": True}
    try:
        batch = [extract(row) for row in rows]
    except ValueError:
        raise HTTPException(409, "Incomplete thread. Check imports and privacy results.") from None
    saved = await store.call("save", engine=VERSION, batch=batch)
    if saved != len(batch):
        raise HTTPException(409, "Evidence changed or could not be validated. Refresh and retry.")
    return {"saved": saved, "done": False}
