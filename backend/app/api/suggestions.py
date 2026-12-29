import os
from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field
from app.rag.generation.decision import decide, publication
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from fastapi.concurrency import run_in_threadpool
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.api.retrieval import RetrievalStore
from app.api.sanitization import private
from app.rag.generation.pipeline import VERSION, Clarification, Suggestion, candidates, compose, context, stop
from app.rag.retrieval.pipeline import rank
from app.rag.triage.pipeline import VERSION as TRIAGE
from app.repositories.sanitization import PrivacyStore
from app.services.auth import current_profile
from app.services.knowledge import VERSION as ENGINE


class Suggestions(PrivacyStore):
    rpc="resolution_job"

    async def job(self,action,target,**kwargs):
        return await self.call(action,target=str(target),engine=ENGINE,
                               triage_engine=TRIAGE,generator=VERSION,**kwargs)


def repository(profile=Depends(current_profile),
               credentials: HTTPAuthorizationCredentials=Depends(HTTPBearer())):
    if profile.role!="agent":
        raise HTTPException(403,"Assigned agents only.")
    return Suggestions(credentials.credentials)


Session=Annotated[Suggestions,Depends(repository)]
router=APIRouter(prefix="/tickets/{target}/suggestions",tags=["Suggestions"],
                 dependencies=[Depends(private)])


@router.get("")
async def read(target: UUID,store: Session):
    report=await store.job("read",target)
    report["automatic"]=os.getenv("SOLVANTA_AUTO_SEND")=="true"
    return report


@router.post("")
async def suggest(target: UUID,store: Session):
    snap=await store.job("source",target)
    hits=[]
    selected=None
    try:
        result=await run_in_threadpool(context,snap)
    except ValueError:
        result=stop("blocked","Check the ticket details and local model configuration.")
    except Exception:
        raise HTTPException(503,"Local query preparation unavailable.") from None
    if not isinstance(result,Suggestion):
        ctx=result
        retrieval=RetrievalStore(store.token)
        found=await retrieval.call("search",**ctx["args"])
        rows=found["rows"]
        result=candidates(ctx,rows)
        top=rank(rows,ctx["hints"],5)
        if not isinstance(result,Suggestion):
            row=result
            if row["rank"]>5:
                result=stop("insufficient","No eligible case among the top five.")
            else:
                evidence=await retrieval.call("evidence",engine=ENGINE,ticket=row["ticket"])
                result=await run_in_threadpool(compose,ctx,row,evidence)
                selected=row
        keys=("id","source_ticket_id","ticket","rank","score","rrf","semantic","keyword",
              "exact","adjustment","reasons")
        hits=[{k:r[k] for k in keys} for r in top]
    assessment=decide(snap,result,selected)
    if assessment["decision"]=="escalation" and (result.reply or isinstance(result, Clarification)):
        result=stop("escalated",assessment["reason"])
    return await store.job("save",target,expected=snap["revision"],payload=result.model_dump(),
                           hits=hits,assessment=assessment)


class Review(BaseModel):
    model_config=ConfigDict(extra="forbid")
    action: Literal["approve","edit","reject","request","manual","escalate","handle","publish"]
    expected: str=Field(min_length=1,max_length=100)
    body: str=Field(default="",max_length=20000)
    queue: Literal["Manual Review","Technical Support","Security Team","Billing Support"]="Manual Review"


async def preview(target,store):
    data=await store.job("outcome",target)
    data["candidate"]=await run_in_threadpool(publication,data)
    data.pop("source",None)
    return data


@router.get("/outcome")
async def outcome(target: UUID,store: Session):
    return await preview(target,store)


@router.post("/review")
async def review(target: UUID,form: Review,store: Session):
    payload=dict(body=form.body.strip(),queue=form.queue)
    if form.action in ("edit","manual","request") and not payload["body"]:
        raise HTTPException(422,"Enter a message first.")
    if form.action=="publish":
        data=await preview(target,store)
        if not data["candidate"] or form.expected!=data["revision"]:
            raise HTTPException(409,"Review the latest confirmed resolution first.")
        payload=data["candidate"]
    return await store.job(form.action,target,expected=form.expected,payload=payload)
