from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.domain.enums import Department, ItemStatus, RequestStatus
from app.domain.models import InboxItem, IncomingInboxItem


class InboxItemIn(BaseModel):
    external_item_id: str = Field(min_length=1)
    patient_id: str = Field(min_length=1)
    department: Department
    status: ItemStatus
    message: str = Field(min_length=1)
    medications: tuple[str, ...] = Field(default_factory=tuple)

    def to_domain(self) -> IncomingInboxItem:
        return IncomingInboxItem(
            external_item_id=self.external_item_id,
            patient_id=self.patient_id,
            department=self.department,
            status=self.status,
            message=self.message,
            medications=self.medications,
        )


class IngestionRequest(BaseModel):
    items: list[InboxItemIn] = Field(min_length=1)

    def to_domain_items(self) -> list[IncomingInboxItem]:
        return [item.to_domain() for item in self.items]


class IngestionResultOut(BaseModel):
    ingested: int = Field(ge=0)
    created: int = Field(ge=0)
    updated: int = Field(ge=0)
    closed_requests: int = Field(ge=0)


class InboxItemAuditOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    external_item_id: str
    patient_id: str
    department: Department
    status: ItemStatus
    message: str
    medications: tuple[str, ...]
    request_id: str | None
    received_at: datetime
    updated_at: datetime
    closed_at: datetime | None = None

    @classmethod
    def from_domain(cls, item: InboxItem) -> InboxItemAuditOut:
        return cls.model_validate(item)


class RequestSummaryOut(BaseModel):
    id: str
    patient_id: str
    department: Department
    status: RequestStatus
    open_item_count: int = Field(ge=0)
    messages: list[str]
    medications: list[str]
    updated_at: datetime


class RequestDetailOut(BaseModel):
    id: str
    patient_id: str
    department: Department
    status: RequestStatus
    open_item_count: int = Field(ge=0)
    messages: list[str]
    medications: list[str]
    open_items: list[InboxItemAuditOut]
    audit_items: list[InboxItemAuditOut]
    opened_at: datetime
    updated_at: datetime
    closed_at: datetime | None = None
