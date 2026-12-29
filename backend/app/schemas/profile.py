from typing import Literal
from uuid import UUID

from pydantic import BaseModel


class Profile(BaseModel):
    id: UUID
    role: Literal["customer", "agent", "admin"]
    full_name: str | None
