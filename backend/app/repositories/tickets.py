import httpx
from fastapi import HTTPException

from app.core.security import auth_client


class Tickets:
    def __init__(self, token):
        self.token = token

    async def request(self, path, params=None, payload=None):
        try:
            async with auth_client(self.token) as client:
                response = await client.request(
                    "POST" if payload is not None else "GET",
                    "/rest/v1/" + path, params=params, json=payload,
                )
                result = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise HTTPException(503, "Ticket service unavailable") from exc
        if response.is_success:
            return result
        code = result.get("code")
        if path == "rpc/triage_queue" and code == "PGRST202":
            # Keep the existing inbox usable while the Phase 9 migration is pending.
            return await self.request("rpc/ticket_queue", params, {})
        if code in ("PGRST202", "42703", "PGRST204"):
            raise HTTPException(503, "Apply the Phase 3 database migration first.")
        if code == "P0002":
            raise HTTPException(404, "Ticket unavailable")
        if code in ("22023", "23514", "23502"):
            raise HTTPException(422, "Check the ticket fields")
        if response.status_code in (401, 403, 409, 429):
            raise HTTPException(response.status_code, "Action unavailable. Refresh and try again.")
        raise HTTPException(503, "Ticket service unavailable")

    async def command(self, op, target=None, data=None):
        result = await self.request("rpc/ticket_command", payload={
            "target": str(target) if target else None, "op": op, "data": data or {},
        })
        return {"id": result}

    async def one(self, ticket_id):
        rows = await self.request("tickets", {"id": f"eq.{ticket_id}"})
        if not rows:
            raise HTTPException(404, "Ticket unavailable")
        return rows[0]
