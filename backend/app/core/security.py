import os
import re

import httpx
from fastapi import HTTPException


def auth_client(token: str) -> httpx.AsyncClient:
    url = os.getenv("SUPABASE_URL", "").rstrip("/")
    key = os.getenv("SUPABASE_PUBLISHABLE_KEY", "")
    if not re.fullmatch(r"https://[a-z0-9-]+\.supabase\.co", url) or not key.startswith("sb_publishable_"):
        raise HTTPException(503, "Supabase is not configured")
    return httpx.AsyncClient(base_url=url, timeout=8, headers={
        "apikey": key, "Authorization": f"Bearer {token}",
    })
