from __future__ import annotations

from collections.abc import Iterable
from datetime import UTC, datetime

from app.domain.enums import Department, ItemStatus, RequestStatus
from app.domain.models import IncomingInboxItem, InboxItem, PatientRequest

DEFAULT_NOW = datetime(2026, 1, 1, tzinfo=UTC)


def make_incoming_inbox_item(
    *,
    external_item_id: str = "external-item-1",
    patient_id: str = "patient-1",
    department: Department = Department.PRIMARY,
    status: ItemStatus = ItemStatus.OPEN,
    message: str = "Patient needs help with a refill.",
    medications: Iterable[str] = (),
) -> IncomingInboxItem:
    return IncomingInboxItem(
        external_item_id=external_item_id,
        patient_id=patient_id,
        department=department,
        status=status,
        message=message,
        medications=tuple(medications),
    )


def make_inbox_item(
    *,
    id: str = "inbox-item-1",
    external_item_id: str = "external-item-1",
    patient_id: str = "patient-1",
    department: Department = Department.PRIMARY,
    status: ItemStatus = ItemStatus.OPEN,
    message: str = "Patient needs help with a refill.",
    medications: Iterable[str] = (),
    request_id: str | None = "request-1",
    received_at: datetime = DEFAULT_NOW,
    updated_at: datetime = DEFAULT_NOW,
    closed_at: datetime | None = None,
) -> InboxItem:
    return InboxItem(
        id=id,
        external_item_id=external_item_id,
        patient_id=patient_id,
        department=department,
        status=status,
        message=message,
        medications=tuple(medications),
        request_id=request_id,
        received_at=received_at,
        updated_at=updated_at,
        closed_at=closed_at,
    )


def make_patient_request(
    *,
    id: str = "request-1",
    patient_id: str = "patient-1",
    department: Department = Department.PRIMARY,
    status: RequestStatus = RequestStatus.OPEN,
    opened_at: datetime = DEFAULT_NOW,
    updated_at: datetime = DEFAULT_NOW,
    closed_at: datetime | None = None,
) -> PatientRequest:
    return PatientRequest(
        id=id,
        patient_id=patient_id,
        department=department,
        status=status,
        opened_at=opened_at,
        updated_at=updated_at,
        closed_at=closed_at,
    )
