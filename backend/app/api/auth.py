from fastapi import APIRouter, Depends, Response

from app.schemas.profile import Profile
from app.services.auth import current_profile, require_admin

router = APIRouter()


@router.get("/auth/me")
def me(response: Response, profile: Profile = Depends(current_profile)) -> Profile:
    response.headers["Cache-Control"] = "no-store"
    return profile


@router.get("/admin/access", dependencies=[Depends(require_admin)])
def admin_access() -> dict[str, bool]:
    return {"authorized": True}
