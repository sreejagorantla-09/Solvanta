import httpx
from fastapi import HTTPException

from app.core.security import auth_client


class Imports:
    def __init__(self, token):
        self.token = token

    async def fetch(self, path, params=None, payload=None):
        try:
            async with auth_client(self.token) as client:
                response = await client.request(
                    "GET" if payload is None else "POST", "/rest/v1/"+path,
                    params=params, json=payload, timeout=45,
                )
            if response.status_code in (401, 403):
                raise HTTPException(response.status_code, "Administrator session required.")
            if response.status_code == 404:
                raise HTTPException(503, "Check the Phase 4 migration and reload the schema.")
            response.raise_for_status()
            return response.json()
        except (httpx.HTTPError, ValueError):
            raise HTTPException(503, "Database request failed. Check import history before retrying.") from None

    async def save(self, fmt, records, report):
        return await self.fetch("rpc/import_history", payload={
            "file_format":fmt, "records":records, "issues":report.model_dump()["errors"],
        })

    async def runs(self, **params):
        return await self.fetch("ingestion_runs", {
            "select":"id,created_at,format,total,inserted,updated,skipped,rejected",
            "order":"created_at.desc,id", **params,
        })

    async def one(self, run_id):
        rows = await self.runs(id=f"eq.{run_id}")
        if not rows:
            raise HTTPException(404, "Import not found")
        return rows[0]
