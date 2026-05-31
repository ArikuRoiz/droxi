from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime

from app.domain.enums import Department, ItemStatus, RequestStatus


def utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True)
class RequestGroupKey:
    patient_id: str
    department: Department


@dataclass(frozen=True)
class IncomingInboxItem:
    external_item_id: str
    patient_id: str
    department: Department
    status: ItemStatus
    message: str
    medications: tuple[str, ...] = field(default_factory=tuple)

    @property
    def is_open(self) -> bool:
        return self.status == ItemStatus.OPEN

    @property
    def is_closed(self) -> bool:
        return self.status == ItemStatus.CLOSED

    @property
    def group_key(self) -> RequestGroupKey:
        return RequestGroupKey(self.patient_id, self.department)


@dataclass
class InboxItem:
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

    @property
    def is_open(self) -> bool:
        return self.status == ItemStatus.OPEN

    @property
    def is_closed(self) -> bool:
        return self.status == ItemStatus.CLOSED

    @property
    def group_key(self) -> RequestGroupKey:
        return RequestGroupKey(self.patient_id, self.department)

    def apply_update(self, incoming: IncomingInboxItem, now: datetime) -> None:
        self.patient_id = incoming.patient_id
        self.department = incoming.department
        self.status = incoming.status
        self.message = incoming.message
        self.medications = incoming.medications
        self.updated_at = now
        self.closed_at = now if incoming.is_closed else None


@dataclass
class PatientRequest:
    id: str
    patient_id: str
    department: Department
    status: RequestStatus
    opened_at: datetime
    updated_at: datetime
    closed_at: datetime | None = None

    @property
    def is_open(self) -> bool:
        return self.status == RequestStatus.OPEN

    @property
    def is_closed(self) -> bool:
        return self.status == RequestStatus.CLOSED

    @property
    def group_key(self) -> RequestGroupKey:
        return RequestGroupKey(self.patient_id, self.department)

    def close(self, now: datetime) -> None:
        self.status = RequestStatus.CLOSED
        self.closed_at = now
        self.updated_at = now

    def touch(self, now: datetime) -> None:
        self.updated_at = now

