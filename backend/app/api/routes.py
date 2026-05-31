from __future__ import annotations

from collections.abc import Iterator

from fastapi import APIRouter, Depends, HTTPException, Request

from app.api.schemas import (
    IngestionRequest,
    IngestionResultOut,
    InboxItemAuditOut,
    RequestDetailOut,
    RequestSummaryOut,
)
from app.application.ingestion_service import IngestionService, IngestionSummary
from app.application.request_queries import (
    InboxItemAudit,
    RequestDetail,
    RequestQueryService,
    RequestSummary,
)
from app.domain.enums import Department, ItemStatus, RequestStatus
from app.infrastructure.database import SqlAlchemyUnitOfWork

router = APIRouter()


# ------------------------------------------------------------------
# Dependency
# ------------------------------------------------------------------

def get_uow(request: Request) -> Iterator[SqlAlchemyUnitOfWork]:
    with SqlAlchemyUnitOfWork(request.app.state.session_factory) as uow:
        yield uow


# ------------------------------------------------------------------
# Routes (thin — no business logic)
# ------------------------------------------------------------------

@router.post("/ingestions", response_model=IngestionResultOut)
def ingest(
    body: IngestionRequest,
    uow: SqlAlchemyUnitOfWork = Depends(get_uow),
) -> IngestionResultOut:
    service = IngestionService(uow)
    summary = service.ingest_batch(body.to_domain_items())
    return _summary_to_response(summary)


@router.get("/requests", response_model=list[RequestSummaryOut])
def list_requests(
    department: Department,
    status: RequestStatus = RequestStatus.OPEN,
    uow: SqlAlchemyUnitOfWork = Depends(get_uow),
) -> list[RequestSummaryOut]:
    service = RequestQueryService(uow)
    return [_summary_out(s) for s in service.list_open_by_department(department)]


@router.get("/requests/{request_id}", response_model=RequestDetailOut)
def get_request(
    request_id: str,
    uow: SqlAlchemyUnitOfWork = Depends(get_uow),
) -> RequestDetailOut:
    service = RequestQueryService(uow)
    detail = service.get_detail(request_id, include_audit=True)
    if detail is None:
        raise HTTPException(status_code=404, detail="Request not found")
    return _detail_out(detail)


@router.get("/items/{external_item_id}", response_model=InboxItemAuditOut)
def get_item(
    external_item_id: str,
    uow: SqlAlchemyUnitOfWork = Depends(get_uow),
) -> InboxItemAuditOut:
    item = uow.inbox_items.get_by_external_id(external_item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Item not found")
    return InboxItemAuditOut.from_domain(item)


# ------------------------------------------------------------------
# Serialisation helpers
# ------------------------------------------------------------------

def _summary_to_response(summary: IngestionSummary) -> IngestionResultOut:
    return IngestionResultOut(
        ingested=summary.ingested,
        created=summary.created,
        updated=summary.updated,
        closed_requests=summary.closed_requests,
    )


def _summary_out(s: RequestSummary) -> RequestSummaryOut:
    return RequestSummaryOut(
        id=s.id,
        patient_id=s.patient_id,
        department=s.department,
        status=s.status,
        open_item_count=s.open_item_count,
        messages=list(s.messages),
        medications=list(s.medications),
        updated_at=s.updated_at,
    )


def _detail_out(detail: RequestDetail) -> RequestDetailOut:
    open_audit = [a for a in detail.audit_items if a.status == ItemStatus.OPEN]
    return RequestDetailOut(
        id=detail.id,
        patient_id=detail.patient_id,
        department=detail.department,
        status=detail.status,
        open_item_count=detail.open_item_count,
        messages=list(detail.messages),
        medications=list(detail.medications),
        open_items=[_audit_item_out(a) for a in open_audit],
        audit_items=[_audit_item_out(a) for a in detail.audit_items],
        opened_at=detail.opened_at,
        updated_at=detail.updated_at,
        closed_at=detail.closed_at,
    )


def _audit_item_out(audit: InboxItemAudit) -> InboxItemAuditOut:
    return InboxItemAuditOut(
        id=audit.id,
        external_item_id=audit.external_item_id,
        patient_id=audit.patient_id,
        department=audit.department,
        status=audit.status,
        message=audit.message,
        medications=audit.medications,
        request_id=audit.request_id,
        received_at=audit.received_at,
        updated_at=audit.updated_at,
        closed_at=audit.closed_at,
    )
