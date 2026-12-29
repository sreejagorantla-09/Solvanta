from uuid import UUID

import httpx
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.security import auth_client
from app.repositories.profiles import read_profile
from app.schemas.profile import Profile


async def current_profile(
    credentials: HTTPAuthorizationCredentials | None = Depends(HTTPBearer(auto_error=False)),
) -> Profile:
    unauthorized = HTTPException(401, "Sign in required", headers={"WWW-Authenticate": "Bearer"})
    if not credentials:
        raise unauthorized
    try:
        async with auth_client(credentials.credentials) as client:
            response = await client.get("/auth/v1/user")
            if response.status_code in (400, 401, 403):
                raise unauthorized
            response.raise_for_status()
            identity = response.json()
            if not isinstance(identity, dict) or not isinstance(identity.get("id"), str):
                raise ValueError("Invalid identity response")
            profile = await read_profile(client, UUID(identity["id"]))
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
        raise HTTPException(503, "Identity service unavailable") from exc
    if not profile:
        raise HTTPException(403, "Profile unavailable")
    return profile


def require_admin(profile: Profile = Depends(current_profile)) -> Profile:
    if profile.role != "admin":
        raise HTTPException(403, "Admin access required")
    return profile
