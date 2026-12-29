from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, Query
from app.api.triage import automatic
from app.rag.triage.pipeline import VERSION
from app.rag.sanitization.pipeline import POLICY

from app.schemas import tickets as s
from app.services.tickets import Desk

router = APIRouter(prefix="/tickets", tags=["Tickets"])
Session = Annotated[Desk, Depends()]


def paging(page: int = Query(1, ge=1, le=100000), limit: int = Query(20, ge=1, le=100)):
    return {"offset": (page - 1) * limit, "limit": limit}


@router.get("")
async def tickets(desk: Session, status: s.Status | None = None, priority: s.Priority | None = None,
                  category: s.Category | None = None, archived: bool = False,
                  search: str = Query("", max_length=100), window: dict = Depends(paging)) -> list[s.Ticket]:
    return await desk.listing(window, status, priority, category, archived, search)


@router.post("", status_code=201)
async def create(form: s.NewTicket, desk: Session, tasks: BackgroundTasks) -> s.Result:
    result = await desk.act("create", form=form)
    tasks.add_task(automatic,desk.repo.token,result["id"])
    return result


@router.get("/summary")
async def summary(desk: Session) -> s.Summary:
    return await desk.repo.request("rpc/ticket_summary", payload={})


@router.get("/referrals")
async def referrals(desk: Session, params=Depends(paging)) -> list[s.RoutedItem]:
    desk.require("agent")
    return await desk.repo.request("rpc/open_referrals", params, {})


@router.get("/queue")
async def queue(desk: Session, window: dict = Depends(paging)) -> list[s.RoutedItem]:
    desk.require("agent")
    return await desk.repo.request("rpc/triage_queue",window,{"version_tag":POLICY,"engine":VERSION})


@router.get("/{ticket_id}")
async def detail(ticket_id: UUID, desk: Session) -> s.Ticket:
    return await desk.repo.one(ticket_id)


@router.get("/{ticket_id}/messages")
async def conversation(ticket_id: UUID, desk: Session, window: dict = Depends(paging)) -> list[s.Message]:
    await desk.repo.one(ticket_id)
    rows = await desk.repo.request("ticket_messages", {
        **window, "ticket_id": f"eq.{ticket_id}", "order": "created_at.desc,id.desc",
    })
    return rows[::-1]


@router.post("/{ticket_id}/messages", status_code=201)
async def reply(ticket_id: UUID, form: s.Reply, desk: Session, tasks: BackgroundTasks) -> s.Result:
    result = await desk.act("reply", ticket_id, form)
    if desk.role=="customer":
        tasks.add_task(automatic,desk.repo.token,result["id"])
    return result


@router.patch("/{ticket_id}")
async def edit(ticket_id: UUID, form: s.Edit, desk: Session) -> s.Result:
    return await desk.act("edit", ticket_id, form)


@router.patch("/{ticket_id}/status")
async def change(ticket_id: UUID, form: s.Change, desk: Session) -> s.Result:
    return await desk.act("status", ticket_id, form)


@router.patch("/{ticket_id}/assignment")
async def claim(ticket_id: UUID, desk: Session) -> s.Result:
    return await desk.act("claim", ticket_id)


@router.post("/{ticket_id}/feedback")
async def feedback(ticket_id: UUID, form: s.Feedback, desk: Session) -> s.Result:
    return await desk.act("feedback", ticket_id, form)


@router.post("/{ticket_id}/reopen")
async def reopen(ticket_id: UUID, desk: Session) -> s.Result:
    return await desk.act("reopen", ticket_id)


@router.delete("/{ticket_id}", summary="Archive a closed ticket without deleting its history")
async def archive(ticket_id: UUID, desk: Session) -> s.Result:
    return await desk.act("archive", ticket_id)
