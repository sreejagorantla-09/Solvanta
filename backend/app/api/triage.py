import logging
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from fastapi.concurrency import run_in_threadpool
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.api.sanitization import private
from app.rag.triage.pipeline import analyze, VERSION, QUEUES
from app.repositories.sanitization import PrivacyStore
from app.schemas.tickets import Edit, Input, Result
from app.services.auth import current_profile


class Store(PrivacyStore):
    rpc = "triage_job"

    async def job(self,action,target,**kwargs):
        return await self.call(action,target=str(target),engine=VERSION,**kwargs)


async def assess(store,target,force=False):
    snapshot = await store.job("source",target)
    if snapshot["fresh"] and not force:
        return {"id":str(target)}
    result = await run_in_threadpool(analyze,snapshot["source"])
    return await store.job("save",target,expected=snapshot["revision"],
                           assessment=snapshot["previous"],payload=result)


async def automatic(token,target):
    # Failure cannot roll back a committed ticket or expose its contents.
    try:
        await assess(Store(token),target)
    except Exception:
        logging.getLogger(__name__).warning("Automatic triage unavailable. Agent analysis required.")


def repository(profile=Depends(current_profile),
               credentials: HTTPAuthorizationCredentials=Depends(HTTPBearer())):
    if profile.role!="agent":
        raise HTTPException(403,"Assigned agent access required.")
    return Store(credentials.credentials)


Session = Annotated[Store,Depends(repository)]
router = APIRouter(prefix="/tickets/{target}/triage",tags=["Triage"],dependencies=[Depends(private)])


class Review(Input):
    assessment: UUID
    revision: str
    correction: Edit | None = None


@router.get("")
async def read(target: UUID,store: Session):
    return await store.job("read",target)


@router.post("")
async def reanalyze(target: UUID,store: Session) -> Result:
    return await assess(store,target,True)


@router.post("/review")
async def review(target: UUID,form: Review,store: Session) -> Result:
    payload=None
    if form.correction:
        payload=form.correction.model_dump()
        payload["queue"]=QUEUES.get(form.correction.category,"Technical Support")
    return await store.job("override" if payload else "accept",target,
                           expected=form.revision,assessment=str(form.assessment),payload=payload)
