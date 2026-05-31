from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from uuid import uuid4

from app.application.ports import UnitOfWork
from app.domain.enums import RequestStatus
from app.domain.models import InboxItem, IncomingInboxItem, PatientRequest, utc_now


Clock = Callable[[], datetime]
IdFactory = Callable[[], str]


@dataclass(frozen=True)
class IngestionSummary:
    ingested: int
    created: int
    updated: int
    closed_requests: int


@dataclass(frozen=True)
class _ItemResult:
    item: InboxItem
    was_created: bool
    closed_request: bool


class IngestionService:
    def __init__(
        self,
        uow: UnitOfWork,
        *,
        clock: Clock = utc_now,
        item_id_factory: IdFactory | None = None,
        request_id_factory: IdFactory | None = None,
    ) -> None:
        self._uow = uow
        self._clock = clock
        self._item_id_factory = item_id_factory or _new_item_id
        self._request_id_factory = request_id_factory or _new_request_id

    def ingest_batch(self, incoming: list[IncomingInboxItem]) -> IngestionSummary:
        """Ingest all items in a single transaction. Rolls back everything on failure."""
        now = self._clock()
        try:
            results = [self._ingest(item, now) for item in incoming]
            self._uow.commit()
        except Exception:
            self._uow.rollback()
            raise
        return _summarise(results)

    # convenience wrapper used by unit tests
    def ingest(self, incoming: IncomingInboxItem) -> InboxItem:
        """Ingest a single item in its own transaction. Used by tests directly."""
        now = self._clock()
        try:
            result = self._ingest(incoming, now)
            self._uow.commit()
        except Exception:
            self._uow.rollback()
            raise
        return result.item

    # ------------------------------------------------------------------
    # Internal orchestration
    # ------------------------------------------------------------------

    def _ingest(self, incoming: IncomingInboxItem, now: datetime) -> _ItemResult:
        existing = self._uow.inbox_items.get_by_external_id(incoming.external_item_id)
        if existing is None:
            return self._create_item(incoming, now)
        return self._update_item(existing, incoming, now)

    def _create_item(self, incoming: IncomingInboxItem, now: datetime) -> _ItemResult:
        request = self._ensure_open_request(incoming, now) if incoming.is_open else None
        item = InboxItem(
            id=self._item_id_factory(),
            external_item_id=incoming.external_item_id,
            patient_id=incoming.patient_id,
            department=incoming.department,
            status=incoming.status,
            message=incoming.message,
            medications=incoming.medications,
            request_id=request.id if request else None,
            received_at=now,
            updated_at=now,
            closed_at=now if incoming.is_closed else None,
        )
        self._uow.inbox_items.save(item)
        return _ItemResult(item=item, was_created=True, closed_request=False)

    def _update_item(
        self,
        item: InboxItem,
        incoming: IncomingInboxItem,
        now: datetime,
    ) -> _ItemResult:
        if self._is_idempotent_reingestion(item, incoming):
            return _ItemResult(item=item, was_created=False, closed_request=False)

        old_request_id = item.request_id
        was_open = item.is_open
        target_request_id = self._target_request_id(item, incoming, now)
        item.apply_update(incoming, now)
        item.request_id = target_request_id
        self._uow.inbox_items.save(item)

        closed_request = False
        if _lost_open_membership(was_open, old_request_id, item):
            closed_request = self._close_request_when_empty(old_request_id, now)
        return _ItemResult(item=item, was_created=False, closed_request=closed_request)

    def _target_request_id(
        self,
        item: InboxItem,
        incoming: IncomingInboxItem,
        now: datetime,
    ) -> str | None:
        if incoming.is_open:
            return self._ensure_open_request(incoming, now).id
        # Closed item stays linked to its last request for audit,
        # even when the department changed in the same update.
        return item.request_id

    def _ensure_open_request(
        self,
        incoming: IncomingInboxItem,
        now: datetime,
    ) -> PatientRequest:
        request = self._uow.patient_requests.find_open_by_group(incoming.group_key)
        if request is None:
            request = self._create_request(incoming, now)
        else:
            request.touch(now)
        self._uow.patient_requests.save(request)
        return request

    def _create_request(
        self,
        incoming: IncomingInboxItem,
        now: datetime,
    ) -> PatientRequest:
        return PatientRequest(
            id=self._request_id_factory(),
            patient_id=incoming.patient_id,
            department=incoming.department,
            status=RequestStatus.OPEN,
            opened_at=now,
            updated_at=now,
        )

    def _close_request_when_empty(
        self,
        request_id: str | None,
        now: datetime,
    ) -> bool:
        """Close the request if it has no remaining open items. Returns True if closed."""
        if request_id is None:
            return False
        request = self._uow.patient_requests.get(request_id)
        if request is None or request.is_closed:
            return False
        if self._uow.inbox_items.list_open_by_request(request_id):
            return False
        request.close(now)
        self._uow.patient_requests.save(request)
        return True

    def _is_idempotent_reingestion(
        self,
        item: InboxItem,
        incoming: IncomingInboxItem,
    ) -> bool:
        if not _same_payload(item, incoming):
            return False
        if incoming.is_closed:
            return True
        return self._item_has_current_open_request(item, incoming)

    def _item_has_current_open_request(
        self,
        item: InboxItem,
        incoming: IncomingInboxItem,
    ) -> bool:
        if item.request_id is None:
            return False
        request = self._uow.patient_requests.get(item.request_id)
        if request is None:
            return False
        return request.is_open and request.group_key == incoming.group_key


# ------------------------------------------------------------------
# Module-level helpers
# ------------------------------------------------------------------

def _summarise(results: list[_ItemResult]) -> IngestionSummary:
    created = sum(1 for r in results if r.was_created)
    updated = sum(1 for r in results if not r.was_created)
    closed = sum(1 for r in results if r.closed_request)
    return IngestionSummary(
        ingested=len(results),
        created=created,
        updated=updated,
        closed_requests=closed,
    )


def _same_payload(item: InboxItem, incoming: IncomingInboxItem) -> bool:
    return (
        item.patient_id == incoming.patient_id
        and item.department == incoming.department
        and item.status == incoming.status
        and item.message == incoming.message
        and item.medications == incoming.medications
    )


def _lost_open_membership(
    was_open: bool,
    old_request_id: str | None,
    item: InboxItem,
) -> bool:
    return was_open and old_request_id is not None and (
        item.is_closed or item.request_id != old_request_id
    )


def _new_item_id() -> str:
    return f"inbox_item_{uuid4().hex}"


def _new_request_id() -> str:
    return f"patient_request_{uuid4().hex}"
