from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

router = APIRouter()


class HealthResponse(BaseModel):
    status: Literal["ok"]
    message: str


@router.get("/health")
def health() -> HealthResponse:
    """Confirm API availability without contacting external services."""
    return HealthResponse(status="ok", message="Solvanta API is running successfully.")
