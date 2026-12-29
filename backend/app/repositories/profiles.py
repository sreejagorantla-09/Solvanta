from uuid import UUID

import httpx

from app.schemas.profile import Profile


async def read_profile(client: httpx.AsyncClient, user_id: UUID) -> Profile | None:
    response = await client.get("/rest/v1/profiles", params={
        "id": f"eq.{user_id}", "select": "id,role,full_name", "limit": 1,
    })
    response.raise_for_status()
    rows = response.json()
    if not isinstance(rows, list) or len(rows) > 1:
        raise ValueError("Invalid profile response")
    if not rows:
        return None
    profile = Profile.model_validate(rows[0])
    return profile if profile.id == user_id else None
