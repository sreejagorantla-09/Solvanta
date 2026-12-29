from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StrictBool

Priority = Literal["low", "medium", "high", "critical"]
Category = Literal["Authentication", "Payment", "Application crash", "Network",
                   "Notifications", "Performance", "General inquiry", "Security", "Other"]
Status = Literal["open", "in_progress", "awaiting_customer", "resolved", "closed"]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class NewTicket(Input):
    subject: str = Field(min_length=1, max_length=200)
    description: str = Field(min_length=1, max_length=20000)
    product: str = Field(min_length=1, max_length=120)
    product_version: str | None = Field(None, max_length=80)
    operating_system: str | None = Field(None, max_length=120)
    error_code: str | None = Field(None, max_length=80)


class Reply(Input):
    body: str = Field(min_length=1, max_length=20000)


class Edit(Input):
    priority: Priority
    category: Category


class Change(Input):
    status: Status


class Feedback(Input):
    resolved: StrictBool
    comment: str = Field(default="", max_length=1000)


class Result(BaseModel):
    id: UUID


class QueueItem(Result):
    reference: int
    priority: Priority | None
    created_at: datetime


class RoutedItem(QueueItem):
    support_queue: str | None = None
    recommended_priority: Priority | None = None
    escalated: bool = False


class Ticket(QueueItem):
    subject: str
    product: str
    product_version: str | None
    operating_system: str | None
    error_code: str | None
    status: Status
    category: str | None
    updated_at: datetime
    archived_at: datetime | None


class Message(Result):
    author_id: UUID
    body: str
    created_at: datetime


class Summary(BaseModel):
    total: int
    active: int
    waiting: int
    resolved: int
