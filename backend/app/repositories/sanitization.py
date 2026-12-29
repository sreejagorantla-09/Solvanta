import os
from uuid import UUID

import httpx
from fastapi import HTTPException

from app.core.security import auth_client
from app.rag.sanitization.pipeline import POLICY


class PrivacyStore:
    rpc = "privacy_job"

    def __init__(self, token):
        self.token = token

    async def call(self, action, **parameters):
        try:
            worker = str(UUID(os.environ.get("SOLVANTA_PRIVACY_WORKER", "")))
        except ValueError:
            raise HTTPException(503, "Configure the privacy worker and restart FastAPI.") from None
        try:
            async with auth_client(self.token) as client:
                response = await client.post(
                    "/rest/v1/rpc/" + self.rpc, headers={"x-privacy-worker":worker},
                    json={"action":action, "version_tag":POLICY, **parameters}, timeout=30,
                )
            if response.status_code == 404:
                if self.rpc == "resolution_job":
                    raise HTTPException(404, "Apply the Phase 11 resolution migration in Supabase, then refresh.")
                if self.rpc == "suggestion_job":
                    raise HTTPException(404, "Apply the Phase 10 generation migration in Supabase, then refresh.")
                if self.rpc == "triage_job":
                    raise HTTPException(404, "Apply the Phase 9 triage migration in Supabase, then refresh.")
                if self.rpc == "retrieval_job":
                    raise HTTPException(404, "Apply the Phase 8 retrieval migration in Supabase, then retry.")
                if self.rpc == "embedding_job":
                    raise HTTPException(404, "Apply the Phase 7 embeddings migration in Supabase, then refresh.")
                if self.rpc == "knowledge_job":
                    raise HTTPException(404, "Apply the Phase 6 knowledge migration in Supabase, then refresh.")
                raise HTTPException(404, "Check the migration or run ID and policy version.")
            if response.status_code == 409:
                raise HTTPException(409, "The ticket or assessment changed. Refresh before reviewing it.")
            if response.status_code == 429:
                raise HTTPException(429, "Storage rate limit reached. Wait a minute, then refresh and resume.")
            if response.status_code in (401,403):
                raise HTTPException(response.status_code, "Check your session and worker configuration.")
            response.raise_for_status()
            return response.json()
        except (httpx.HTTPError, ValueError):
            raise HTTPException(503, "Storage unavailable. Refresh the run before retrying.") from None
