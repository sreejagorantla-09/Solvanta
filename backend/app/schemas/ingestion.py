from datetime import datetime, timezone
from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, Field, StrictBool, field_validator, model_validator
from app.schemas.tickets import Category, Input, Priority


class Message(Input):
    sequence_no: int = Field(strict=True, ge=1)
    speaker: Literal["customer", "agent"]
    timestamp: AwareDatetime
    body: str = Field(min_length=1, max_length=10000)

    @field_validator("timestamp")
    @classmethod
    def utc(cls, value):
        return value.astimezone(timezone.utc)


class Historical(Input):
    source_ticket_id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,80}$")
    subject: str = Field(min_length=1, max_length=200)
    product: str = Field(min_length=1, max_length=120)
    product_version: str = Field("", max_length=80)
    operating_system: str = Field("", max_length=120)
    error_codes: list[str] = Field(default_factory=list, max_length=20)
    category: Category
    subtype: str = Field("", max_length=80)
    priority: Priority
    status: Literal["resolved", "unresolved", "reopened"]
    is_verified: StrictBool
    verification_sequence: int | None = Field(None, strict=True, ge=1)
    messages: list[Message] = Field(min_length=1, max_length=100)

    @model_validator(mode="after")
    def thread(self):
        self.messages.sort(key=lambda m: m.sequence_no)
        for i, msg in enumerate(self.messages):
            if msg.sequence_no != i+1 or (i and msg.timestamp < self.messages[i-1].timestamp):
                raise ValueError("sequence")
        seq = self.verification_sequence
        if self.is_verified:
            if (self.status != "resolved" or seq != len(self.messages)
                    or self.messages[-1].speaker != "customer"
                    or not any(m.speaker == "agent" for m in self.messages[:-1])):
                raise ValueError("evidence")
        elif seq is not None:
            raise ValueError("evidence")
        return self


class Issue(Input):
    position: int
    reason: str


class Preview(Input):
    total: int
    valid: int
    rejected: int
    messages: int
    verified: int
    errors: list[Issue]


class Run(Input):
    id: UUID
    created_at: datetime
    format: str
    total: int
    inserted: int
    updated: int
    skipped: int
    rejected: int


class Summary(Input):
    runs: int
    tickets: int
    messages: int
    verified: int
