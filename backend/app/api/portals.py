from datetime import datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict

from app.repositories.tickets import Tickets
from app.services.auth import require_admin


def private(response: Response):
    response.headers["Cache-Control"] = "private, no-store"


router = APIRouter(prefix="/admin/portal", tags=["Administration"],
                   dependencies=[Depends(require_admin), Depends(private)])


async def call(credentials, op, **values):
    try:
        return await Tickets(credentials.credentials).request("rpc/portal_admin", payload={"op": op, **values})
    except HTTPException as exc:
        if exc.status_code == 409:
            raise HTTPException(409, "Refresh the user list. Resolve active tickets before changing roles.") from None
        if exc.status_code == 503 and "Phase 3" in exc.detail:
            raise HTTPException(503, "Apply the Phase 12 portal migration in Supabase.") from None
        raise


@router.get("/overview")
async def overview(credentials: HTTPAuthorizationCredentials = Depends(HTTPBearer())):
    return await call(credentials, "overview")


@router.get("/users")
async def users(credentials: HTTPAuthorizationCredentials = Depends(HTTPBearer()),
                term: str = Query("", max_length=120), role: Literal["", "customer", "agent", "admin"] = "",
                page: int = Query(1, ge=1, le=100000)):
    return await call(credentials, "users", term=term.strip(), filter_role=role, page_no=page)


@router.get("/history")
async def history(credentials: HTTPAuthorizationCredentials = Depends(HTTPBearer())):
    return await call(credentials, "history")


class Change(BaseModel):
    model_config = ConfigDict(extra="forbid")
    previous_role: Literal["agent", "customer"]
    desired_role: Literal["agent", "customer"]
    expected: datetime


@router.patch("/users/{target}")
async def change(target: UUID, form: Change, credentials: HTTPAuthorizationCredentials = Depends(HTTPBearer())):
    return await call(credentials, "change", target=str(target), **form.model_dump(mode="json"))
