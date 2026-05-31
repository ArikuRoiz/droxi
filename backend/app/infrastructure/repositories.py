from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.application.ports import InboxItemRepository, PatientRequestRepository
from app.domain.enums import Department, ItemStatus, RequestStatus
from app.domain.models import InboxItem, PatientRequest, RequestGroupKey
from app.infrastructure.orm import InboxItemRow, PatientRequestRow


class SqlAlchemyInboxItemRepository(InboxItemRepository):
    def __init__(self, session: Session) -> None:
        self._session = session

    def get_by_external_id(self, external_item_id: str) -> InboxItem | None:
        row = self._session.scalar(
            select(InboxItemRow).where(
                InboxItemRow.external_item_id == external_item_id,
            ),
        )
        return _inbox_item_from_row(row) if row else None

    def save(self, item: InboxItem) -> None:
        row = self._session.get(InboxItemRow, item.id)
        if row is None:
            self._session.add(_inbox_item_to_row(item))
        else:
            _copy_inbox_item_to_row(item, row)
        # Flush so the request emptiness check (list_open_by_request) within the
        # same batch transaction sees this status change. Mirrors the request repo.
        self._session.flush()

    def list_open_by_request(self, request_id: str) -> list[InboxItem]:
        rows = self._session.scalars(
            select(InboxItemRow)
            .where(
                InboxItemRow.request_id == request_id,
                InboxItemRow.status == ItemStatus.OPEN.value,
            )
            .order_by(InboxItemRow.received_at, InboxItemRow.id),
        )
        return [_inbox_item_from_row(row) for row in rows]

    def list_by_request(self, request_id: str) -> list[InboxItem]:
        rows = self._session.scalars(
            select(InboxItemRow)
            .where(InboxItemRow.request_id == request_id)
            .order_by(InboxItemRow.received_at, InboxItemRow.id),
        )
        return [_inbox_item_from_row(row) for row in rows]


class SqlAlchemyPatientRequestRepository(PatientRequestRepository):
    def __init__(self, session: Session) -> None:
        self._session = session

    def get(self, request_id: str) -> PatientRequest | None:
        row = self._session.get(PatientRequestRow, request_id)
        return _patient_request_from_row(row) if row else None

    def find_open_by_group(self, group_key: RequestGroupKey) -> PatientRequest | None:
        row = self._session.scalar(
            select(PatientRequestRow).where(
                PatientRequestRow.patient_id == group_key.patient_id,
                PatientRequestRow.department == group_key.department.value,
                PatientRequestRow.status == RequestStatus.OPEN.value,
            ),
        )
        return _patient_request_from_row(row) if row else None

    def list_by_department(
        self,
        department: Department,
        status: RequestStatus,
    ) -> list[PatientRequest]:
        rows = self._session.scalars(
            select(PatientRequestRow)
            .where(
                PatientRequestRow.department == department.value,
                PatientRequestRow.status == status.value,
            )
            .order_by(PatientRequestRow.updated_at.desc(), PatientRequestRow.id),
        )
        return [_patient_request_from_row(row) for row in rows]

    def save(self, request: PatientRequest) -> None:
        row = self._session.get(PatientRequestRow, request.id)
        if row is None:
            self._session.add(_patient_request_to_row(request))
        else:
            _copy_patient_request_to_row(request, row)
        # Flush so subsequent find_open_by_group queries within the same
        # batch transaction can see this request without committing.
        self._session.flush()


def _inbox_item_from_row(row: InboxItemRow) -> InboxItem:
    return InboxItem(
        id=row.id,
        external_item_id=row.external_item_id,
        patient_id=row.patient_id,
        department=Department(row.department),
        status=ItemStatus(row.status),
        message=row.message,
        medications=tuple(row.medications),
        request_id=row.request_id,
        received_at=row.received_at,
        updated_at=row.updated_at,
        closed_at=row.closed_at,
    )


def _inbox_item_to_row(item: InboxItem) -> InboxItemRow:
    row = InboxItemRow(id=item.id)
    _copy_inbox_item_to_row(item, row)
    return row


def _copy_inbox_item_to_row(item: InboxItem, row: InboxItemRow) -> None:
    row.external_item_id = item.external_item_id
    row.patient_id = item.patient_id
    row.department = item.department.value
    row.status = item.status.value
    row.message = item.message
    row.medications = list(item.medications)
    row.request_id = item.request_id
    row.received_at = item.received_at
    row.updated_at = item.updated_at
    row.closed_at = item.closed_at


def _patient_request_from_row(row: PatientRequestRow) -> PatientRequest:
    return PatientRequest(
        id=row.id,
        patient_id=row.patient_id,
        department=Department(row.department),
        status=RequestStatus(row.status),
        opened_at=row.opened_at,
        updated_at=row.updated_at,
        closed_at=row.closed_at,
    )


def _patient_request_to_row(request: PatientRequest) -> PatientRequestRow:
    row = PatientRequestRow(id=request.id)
    _copy_patient_request_to_row(request, row)
    return row


def _copy_patient_request_to_row(
    request: PatientRequest,
    row: PatientRequestRow,
) -> None:
    row.patient_id = request.patient_id
    row.department = request.department.value
    row.status = request.status.value
    row.opened_at = request.opened_at
    row.updated_at = request.updated_at
    row.closed_at = request.closed_at
