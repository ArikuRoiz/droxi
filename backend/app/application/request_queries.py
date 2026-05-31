from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Iterable

from app.application.ports import UnitOfWork
from app.domain.enums import Department, ItemStatus, RequestStatus
from app.domain.models import InboxItem, PatientRequest


@dataclass(frozen=True)
class RequestSummary:
    id: str
    patient_id: str
    department: Department
    status: RequestStatus
    open_item_count: int
    messages: tuple[str, ...]
    medications: tuple[str, ...]
    updated_at: datetime


@dataclass(frozen=True)
class InboxItemAudit:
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
    closed_at: datetime | None

    @classmethod
    def from_item(cls, item: InboxItem) -> InboxItemAudit:
        return cls(
            id=item.id,
            external_item_id=item.external_item_id,
            patient_id=item.patient_id,
            department=item.department,
            status=item.status,
            message=item.message,
            medications=item.medications,
            request_id=item.request_id,
            received_at=item.received_at,
            updated_at=item.updated_at,
            closed_at=item.closed_at,
        )


@dataclass(frozen=True)
class RequestDetail:
    id: str
    patient_id: str
    department: Department
    status: RequestStatus
    opened_at: datetime
    updated_at: datetime
    closed_at: datetime | None
    open_item_count: int
    messages: tuple[str, ...]
    medications: tuple[str, ...]
    audit_items: tuple[InboxItemAudit, ...] = ()


@dataclass(frozen=True)
class _ActiveContent:
    item_count: int
    messages: tuple[str, ...]
    medications: tuple[str, ...]


class RequestQueryService:
    def __init__(self, uow: UnitOfWork) -> None:
        self._uow = uow

    def list_open_by_department(self, department: Department) -> list[RequestSummary]:
        requests = self._uow.patient_requests.list_by_department(
            department,
            RequestStatus.OPEN,
        )
        return [self._summary_for(request) for request in _recent_first(requests)]

    def get_detail(
        self,
        request_id: str,
        *,
        include_audit: bool = False,
    ) -> RequestDetail | None:
        request = self._uow.patient_requests.get(request_id)
        if request is None:
            return None

        active_content = self._active_content_for(request)
        audit_items = self._audit_items_for(request) if include_audit else ()
        return _detail_from(request, active_content, audit_items)

    def _summary_for(self, request: PatientRequest) -> RequestSummary:
        content = self._active_content_for(request)
        return RequestSummary(
            id=request.id,
            patient_id=request.patient_id,
            department=request.department,
            status=request.status,
            open_item_count=content.item_count,
            messages=content.messages,
            medications=content.medications,
            updated_at=request.updated_at,
        )

    def _active_content_for(self, request: PatientRequest) -> _ActiveContent:
        items = self._uow.inbox_items.list_open_by_request(request.id)
        open_items = _open_items(items)
        return _ActiveContent(
            item_count=len(open_items),
            messages=tuple(item.message for item in open_items),
            medications=_unique_medications(open_items),
        )

    def _audit_items_for(self, request: PatientRequest) -> tuple[InboxItemAudit, ...]:
        items = self._uow.inbox_items.list_by_request(request.id)
        return tuple(InboxItemAudit.from_item(item) for item in items)


def _detail_from(
    request: PatientRequest,
    content: _ActiveContent,
    audit_items: tuple[InboxItemAudit, ...],
) -> RequestDetail:
    return RequestDetail(
        id=request.id,
        patient_id=request.patient_id,
        department=request.department,
        status=request.status,
        opened_at=request.opened_at,
        updated_at=request.updated_at,
        closed_at=request.closed_at,
        open_item_count=content.item_count,
        messages=content.messages,
        medications=content.medications,
        audit_items=audit_items,
    )


def _open_items(items: Iterable[InboxItem]) -> tuple[InboxItem, ...]:
    return tuple(item for item in items if item.is_open)


def _unique_medications(items: Iterable[InboxItem]) -> tuple[str, ...]:
    seen: set[str] = set()
    medications: list[str] = []
    for item in items:
        for medication in item.medications:
            if medication in seen:
                continue
            seen.add(medication)
            medications.append(medication)
    return tuple(medications)


def _recent_first(requests: Iterable[PatientRequest]) -> list[PatientRequest]:
    return sorted(requests, key=lambda request: request.updated_at, reverse=True)
