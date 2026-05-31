from __future__ import annotations

from typing import Protocol

from app.domain.enums import Department, RequestStatus
from app.domain.models import InboxItem, PatientRequest, RequestGroupKey


class InboxItemRepository(Protocol):
    def get_by_external_id(self, external_item_id: str) -> InboxItem | None:
        raise NotImplementedError

    def save(self, item: InboxItem) -> None:
        raise NotImplementedError

    def list_open_by_request(self, request_id: str) -> list[InboxItem]:
        raise NotImplementedError

    def list_by_request(self, request_id: str) -> list[InboxItem]:
        raise NotImplementedError


class PatientRequestRepository(Protocol):
    def get(self, request_id: str) -> PatientRequest | None:
        raise NotImplementedError

    def find_open_by_group(self, group_key: RequestGroupKey) -> PatientRequest | None:
        raise NotImplementedError

    def list_by_department(
        self,
        department: Department,
        status: RequestStatus,
    ) -> list[PatientRequest]:
        raise NotImplementedError

    def save(self, request: PatientRequest) -> None:
        raise NotImplementedError


class UnitOfWork(Protocol):
    inbox_items: InboxItemRepository
    patient_requests: PatientRequestRepository

    def commit(self) -> None:
        raise NotImplementedError

    def rollback(self) -> None:
        raise NotImplementedError

