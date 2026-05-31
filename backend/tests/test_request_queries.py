from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from app.application.request_queries import RequestQueryService
from app.domain.enums import Department, ItemStatus, RequestStatus
from app.domain.models import InboxItem, PatientRequest, RequestGroupKey


BASE_TIME = datetime(2026, 5, 31, 10, tzinfo=UTC)


@dataclass
class FakeInboxItemRepository:
    items: list[InboxItem]

    def get_by_external_id(self, external_item_id: str) -> InboxItem | None:
        return next(
            (
                item
                for item in self.items
                if item.external_item_id == external_item_id
            ),
            None,
        )

    def save(self, item: InboxItem) -> None:
        self.items.append(item)

    def list_open_by_request(self, request_id: str) -> list[InboxItem]:
        return [item for item in self.items if item.request_id == request_id]

    def list_by_request(self, request_id: str) -> list[InboxItem]:
        return [item for item in self.items if item.request_id == request_id]


@dataclass
class FakePatientRequestRepository:
    requests: list[PatientRequest]

    def get(self, request_id: str) -> PatientRequest | None:
        return next(
            (request for request in self.requests if request.id == request_id),
            None,
        )

    def find_open_by_group(self, group_key: RequestGroupKey) -> PatientRequest | None:
        return next(
            (
                request
                for request in self.requests
                if request.group_key == group_key and request.is_open
            ),
            None,
        )

    def list_by_department(
        self,
        department: Department,
        status: RequestStatus,
    ) -> list[PatientRequest]:
        return [
            request
            for request in self.requests
            if request.department == department and request.status == status
        ]

    def save(self, request: PatientRequest) -> None:
        self.requests.append(request)


@dataclass
class FakeUnitOfWork:
    inbox_items: FakeInboxItemRepository
    patient_requests: FakePatientRequestRepository

    def commit(self) -> None:
        pass

    def rollback(self) -> None:
        pass


def test_open_request_listing_filters_by_department() -> None:
    service = RequestQueryService(
        _uow(
            requests=[
                _request("req-primary", "patient-1", Department.PRIMARY),
                _request("req-derm", "patient-2", Department.DERMATOLOGY),
            ],
            items=[
                _item("item-1", "req-primary", "patient-1", Department.PRIMARY),
                _item("item-2", "req-derm", "patient-2", Department.DERMATOLOGY),
            ],
        ),
    )

    summaries = service.list_open_by_department(Department.PRIMARY)

    assert [summary.id for summary in summaries] == ["req-primary"]


def test_closed_requests_are_excluded_from_default_listing() -> None:
    service = RequestQueryService(
        _uow(
            requests=[
                _request("req-open", "patient-1", Department.PRIMARY),
                _request(
                    "req-closed",
                    "patient-2",
                    Department.PRIMARY,
                    status=RequestStatus.CLOSED,
                ),
            ],
            items=[
                _item("item-open", "req-open", "patient-1", Department.PRIMARY),
                _item(
                    "item-closed",
                    "req-closed",
                    "patient-2",
                    Department.PRIMARY,
                    status=ItemStatus.CLOSED,
                ),
            ],
        ),
    )

    summaries = service.list_open_by_department(Department.PRIMARY)

    assert [summary.id for summary in summaries] == ["req-open"]


def test_active_request_summaries_include_only_open_item_messages() -> None:
    service = RequestQueryService(
        _uow(
            requests=[_request("req-1", "patient-1", Department.PRIMARY)],
            items=[
                _item(
                    "item-open",
                    "req-1",
                    "patient-1",
                    Department.PRIMARY,
                    message="Open refill question",
                ),
                _item(
                    "item-closed",
                    "req-1",
                    "patient-1",
                    Department.PRIMARY,
                    status=ItemStatus.CLOSED,
                    message="Resolved rash concern",
                ),
            ],
        ),
    )

    summary = service.list_open_by_department(Department.PRIMARY)[0]

    assert summary.messages == ("Open refill question",)
    assert summary.open_item_count == 1


def test_active_request_summaries_preserve_unique_open_medications() -> None:
    service = RequestQueryService(
        _uow(
            requests=[_request("req-1", "patient-1", Department.PRIMARY)],
            items=[
                _item(
                    "item-1",
                    "req-1",
                    "patient-1",
                    Department.PRIMARY,
                    medications=("Atorvastatin", "Metformin"),
                ),
                _item(
                    "item-2",
                    "req-1",
                    "patient-1",
                    Department.PRIMARY,
                    medications=("Metformin", "Lisinopril"),
                ),
                _item(
                    "item-closed",
                    "req-1",
                    "patient-1",
                    Department.PRIMARY,
                    status=ItemStatus.CLOSED,
                    medications=("Prednisone",),
                ),
            ],
        ),
    )

    summary = service.list_open_by_department(Department.PRIMARY)[0]

    assert summary.medications == ("Atorvastatin", "Metformin", "Lisinopril")


def test_request_detail_can_include_historical_closed_items_for_audit() -> None:
    service = RequestQueryService(
        _uow(
            requests=[_request("req-1", "patient-1", Department.RADIOLOGY)],
            items=[
                _item(
                    "item-open",
                    "req-1",
                    "patient-1",
                    Department.RADIOLOGY,
                    message="Need MRI result",
                ),
                _item(
                    "item-closed",
                    "req-1",
                    "patient-1",
                    Department.RADIOLOGY,
                    status=ItemStatus.CLOSED,
                    message="Prior X-ray question",
                    medications=("Ibuprofen",),
                ),
            ],
        ),
    )

    detail = service.get_detail("req-1", include_audit=True)

    assert detail is not None
    assert detail.messages == ("Need MRI result",)
    assert [item.external_item_id for item in detail.audit_items] == [
        "item-open",
        "item-closed",
    ]
    assert detail.audit_items[1].message == "Prior X-ray question"
    assert detail.audit_items[1].status == ItemStatus.CLOSED


def _uow(
    requests: list[PatientRequest],
    items: list[InboxItem],
) -> FakeUnitOfWork:
    return FakeUnitOfWork(
        inbox_items=FakeInboxItemRepository(items),
        patient_requests=FakePatientRequestRepository(requests),
    )


def _request(
    request_id: str,
    patient_id: str,
    department: Department,
    *,
    status: RequestStatus = RequestStatus.OPEN,
) -> PatientRequest:
    return PatientRequest(
        id=request_id,
        patient_id=patient_id,
        department=department,
        status=status,
        opened_at=BASE_TIME,
        updated_at=BASE_TIME + timedelta(minutes=5),
        closed_at=BASE_TIME + timedelta(minutes=10)
        if status == RequestStatus.CLOSED
        else None,
    )


def _item(
    external_item_id: str,
    request_id: str,
    patient_id: str,
    department: Department,
    *,
    status: ItemStatus = ItemStatus.OPEN,
    message: str = "Patient message",
    medications: tuple[str, ...] = (),
) -> InboxItem:
    return InboxItem(
        id=f"internal-{external_item_id}",
        external_item_id=external_item_id,
        patient_id=patient_id,
        department=department,
        status=status,
        message=message,
        medications=medications,
        request_id=request_id,
        received_at=BASE_TIME,
        updated_at=BASE_TIME + timedelta(minutes=1),
        closed_at=BASE_TIME + timedelta(minutes=2) if status == ItemStatus.CLOSED else None,
    )
