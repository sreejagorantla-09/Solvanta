from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.api.sanitization import private
from app.rag.retrieval.pipeline import Search, prepare, rank
from app.repositories.sanitization import PrivacyStore
from app.services.auth import current_profile
from app.services.knowledge import VERSION


def staff(profile=Depends(current_profile)):
    if profile.role not in ("admin","agent"):
        raise HTTPException(403,"Staff access required.")


router = APIRouter(prefix="/retrieval",tags=["Retrieval"],dependencies=[Depends(staff),Depends(private)])


class RetrievalStore(PrivacyStore):
    rpc = "retrieval_job"


def repository(credentials: HTTPAuthorizationCredentials = Depends(HTTPBearer())):
    return RetrievalStore(credentials.credentials)


Store = Annotated[RetrievalStore, Depends(repository)]


@router.post("/search")
async def search(request: Request,store: Store):
    # Avoid returning the original input in framework validation errors.
    raw = bytearray()
    async for part in request.stream():
        if len(raw)+len(part)>20000:
            raise HTTPException(413,"Search request too large.")
        raw.extend(part)
    try:
        query = Search.model_validate_json(raw)
        params,hints = await run_in_threadpool(prepare,query)
    except ValueError:
        raise HTTPException(422,"Check the complaint and filters. Exact search needs a complete code. Privacy checks must pass.") from None
    except Exception:
        raise HTTPException(503,"Search preparation unavailable. Check the local models.") from None
    data = await store.call("search",**params)
    warning = None
    if params.get("query_vector") and data["eligible"] and not data["semantic_ready"]:
        warning = "No compatible vectors. Check the Embedding Center."
    return {"results":rank(data["rows"],hints,query.limit),"warning":warning,"eligible":data["eligible"]}


@router.get("/evidence/{ticket}")
async def evidence(ticket: UUID,store: Store):
    messages = await store.call("evidence",engine=VERSION,ticket=str(ticket))
    if not messages:
        raise HTTPException(404,"Evidence no longer available. Repeat the search.")
    return messages
