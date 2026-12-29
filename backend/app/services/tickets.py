from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.repositories.tickets import Tickets
from app.schemas.profile import Profile
from app.services.auth import current_profile

TRANSITIONS = {
    "open": {"in_progress"},
    "in_progress": {"awaiting_customer", "resolved"},
    "awaiting_customer": {"in_progress", "resolved"},
    "resolved": {"closed"},
    "closed": set(),
}


class Desk:
    def __init__(self, profile: Profile = Depends(current_profile),
                 credentials: HTTPAuthorizationCredentials = Depends(HTTPBearer())):
        self.role = profile.role
        self.require("agent", "customer")
        self.repo = Tickets(credentials.credentials)

    def require(self, *roles):
        if self.role not in roles:
            raise HTTPException(403, "Role not permitted")

    async def act(self, op, target=None, form=None):
        if op in ("claim", "status", "edit"):
            self.require("agent")
        if op in ("create", "feedback", "archive"):
            self.require("customer")
        if op == "status":
            ticket = await self.repo.one(target)
            if form.status not in TRANSITIONS[ticket["status"]]:
                raise HTTPException(409, "Invalid status transition")
        return await self.repo.command(op, target, form.model_dump() if form else None)

    async def listing(self, paging, status, priority, category, archived, search=""):
        params = {**paging, "order": "updated_at.desc,id"}
        term = search.strip()
        if term:
            number = term.upper().removeprefix("SOL-")
            if number.isascii() and number.isdigit() and len(number) <= 18:
                params["reference"] = "eq." + number
            else:
                literal = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
                params["subject"] = "ilike.*" + literal + "*"
        if self.role == "customer":
            params["archived_at"] = "not.is.null" if archived else "is.null"
        for key, value in (("status", status), ("priority", priority), ("category", category)):
            if value:
                params[key] = "eq." + value
        return await self.repo.request("tickets", params)
