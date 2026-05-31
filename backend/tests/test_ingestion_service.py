from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from app.application.ingestion_service import IngestionService
from app.application.ports import InboxItemRepository, PatientRequestRepository
from app.domain.enums import Department, ItemStatus, RequestStatus
from app.domain.models import InboxItem, IncomingInboxItem, PatientRequest, RequestGroupKey


@dataclass
class InMemoryInboxItemRepository(InboxItemRepository):
    items: dict[str, InboxItem] = field(default_factory=dict)

    def get_by_external_id(self, external_item_id: str) -> InboxItem | None:
        for item in self.items.values():
            if item.external_item_id == external_item_id:
                return item
        return None

    def save(self, item: InboxItem) -> None:
        self.items[item.id] = item

    def list_open_by_request(self, request_id: str) -> list[InboxItem]:
        return [
            item
            for item in self.items.values()
            if item.request_id == request_id and item.is_open
        ]

    def list_by_request(self, request_id: str) -> list[InboxItem]:
        return [item for item in self.items.values() if item.request_id == request_id]


@dataclass
class InMemoryPatientRequestRepository(PatientRequestRepository):
    requests: dict[str, PatientRequest] = field(default_factory=dict)

    def get(self, request_id: str) -> PatientRequest | None:
        return self.requests.get(request_id)

    def find_open_by_group(self, group_key: RequestGroupKey) -> PatientRequest | None:
        for request in self.requests.values():
            if request.group_key == group_key and request.is_open:
                return request
        return None

    def list_by_department(
        self,
        department: Department,
        status: RequestStatus,
    ) -> list[PatientRequest]:
        return [
            request
            for request in self.requests.values()
            if request.department == department and request.status == status
        ]

    def save(self, request: PatientRequest) -> None:
        self.requests[request.id] = request


@dataclass
class FakeUnitOfWork:
    inbox_items: InMemoryInboxItemRepository = field(
        default_factory=InMemoryInboxItemRepository
    )
    patient_requests: InMemoryPatientRequestRepository = field(
        default_factory=InMemoryPatientRequestRepository
    )
    commits: int = 0
    rollbacks: int = 0

    def commit(self) -> None:
        self.commits += 1

    def rollback(self) -> None:
        self.rollbacks += 1


class SequenceIds:
    def __init__(self, prefix: str) -> None:
        self._prefix = prefix
        self._next_value = 1

    def __call__(self) -> str:
        value = f"{self._prefix}-{self._next_value}"
        self._next_value += 1
        return value


class Clock:
    def __init__(self) -> None:
        self.now = datetime(2026, 1, 1, tzinfo=UTC)

    def __call__(self) -> datetime:
        current = self.now
        self.now += timedelta(minutes=1)
        return current


def make_service(uow: FakeUnitOfWork, clock: Clock | None = None) -> IngestionService:
    return IngestionService(
        uow,
        clock=clock or Clock(),
        item_id_factory=SequenceIds("item"),
        request_id_factory=SequenceIds("request"),
    )


def incoming(
    external_item_id: str,
    *,
    patient_id: str = "patient-1",
    department: Department = Department.PRIMARY,
    status: ItemStatus = ItemStatus.OPEN,
    message: str = "Please review",
    medications: tuple[str, ...] = (),
) -> IncomingInboxItem:
    return IncomingInboxItem(
        external_item_id=external_item_id,
        patient_id=patient_id,
        department=department,
        status=status,
        message=message,
        medications=medications,
    )


def test_new_open_items_create_or_join_open_request() -> None:
    uow = FakeUnitOfWork()
    service = make_service(uow)

    first = service.ingest(incoming("external-1"))
    second = service.ingest(incoming("external-2"))

    assert first.request_id == "request-1"
    assert second.request_id == "request-1"
    assert len(uow.patient_requests.requests) == 1
    assert uow.patient_requests.get("request-1").status == RequestStatus.OPEN  # type: ignore[union-attr]
    assert uow.commits == 2


def test_reingesting_same_item_is_idempotent() -> None:
    clock = Clock()
    uow = FakeUnitOfWork()
    service = make_service(uow, clock)

    first = service.ingest(incoming("external-1", message="Original"))
    first_updated_at = first.updated_at
    repeated = service.ingest(incoming("external-1", message="Original"))

    assert repeated.id == first.id
    assert repeated.request_id == first.request_id
    assert repeated.updated_at == first_updated_at
    assert len(uow.inbox_items.items) == 1
    assert len(uow.patient_requests.requests) == 1


def test_reingestion_updates_message_and_medications() -> None:
    uow = FakeUnitOfWork()
    service = make_service(uow)

    item = service.ingest(incoming("external-1", message="Original"))
    updated = service.ingest(
        incoming("external-1", message="Updated", medications=("atorvastatin",))
    )

    assert updated.id == item.id
    assert updated.message == "Updated"
    assert updated.medications == ("atorvastatin",)
    assert updated.request_id == item.request_id


def test_closing_one_item_keeps_request_open_until_last_item_closes() -> None:
    uow = FakeUnitOfWork()
    service = make_service(uow)

    first = service.ingest(incoming("external-1"))
    second = service.ingest(incoming("external-2"))
    closed_first = service.ingest(incoming("external-1", status=ItemStatus.CLOSED))

    request = uow.patient_requests.get(first.request_id or "")
    assert closed_first.is_closed
    assert second.is_open
    assert request is not None
    assert request.status == RequestStatus.OPEN

    service.ingest(incoming("external-2", status=ItemStatus.CLOSED))

    assert request.status == RequestStatus.CLOSED
    assert request.closed_at is not None


def test_department_reassignment_moves_item_and_closes_empty_old_request() -> None:
    uow = FakeUnitOfWork()
    service = make_service(uow)

    item = service.ingest(incoming("external-1", department=Department.DERMATOLOGY))
    old_request_id = item.request_id
    moved = service.ingest(incoming("external-1", department=Department.RADIOLOGY))

    old_request = uow.patient_requests.get(old_request_id or "")
    new_request = uow.patient_requests.get(moved.request_id or "")
    assert old_request is not None
    assert old_request.status == RequestStatus.CLOSED
    assert new_request is not None
    assert new_request.status == RequestStatus.OPEN
    assert new_request.department == Department.RADIOLOGY
    assert moved.request_id != old_request_id


def test_new_item_after_closed_request_creates_new_request() -> None:
    uow = FakeUnitOfWork()
    service = make_service(uow)

    first = service.ingest(incoming("external-1"))
    service.ingest(incoming("external-1", status=ItemStatus.CLOSED))
    second = service.ingest(incoming("external-2"))

    first_request = uow.patient_requests.get(first.request_id or "")
    second_request = uow.patient_requests.get(second.request_id or "")
    assert first_request is not None
    assert first_request.status == RequestStatus.CLOSED
    assert second_request is not None
    assert second_request.status == RequestStatus.OPEN
    assert second.request_id != first.request_id
