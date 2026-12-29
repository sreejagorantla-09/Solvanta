from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel


class Run(BaseModel):
    id: UUID
    scope: Literal["historical", "live"]
    policy_version: str
    started_at: datetime
    completed_at: datetime | None
    total: int
    pending: int
    passed: int
    skipped: int
    quarantined: int
    failed: int


class Summary(BaseModel):
    total: int
    passed: int
    blocked: int
    pending: int
    counts: dict[str,int]


class Sample(BaseModel):
    id: UUID
    kind: str
    status: str
    sanitized_text: str | None
    entity_counts: dict[str,int]


class Preview(BaseModel):
    status: str
    text: str | None
    counts: dict[str,int]
    reason: str | None
