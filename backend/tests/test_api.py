from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.routes import get_uow
from app.infrastructure.database import SqlAlchemyUnitOfWork
from app.infrastructure.orm import Base
from app.main import create_app


# ------------------------------------------------------------------
# Fixtures
# ------------------------------------------------------------------

@pytest.fixture()
def client() -> Iterator[TestClient]:
    # StaticPool keeps a single connection so all sessions — including
    # create_all and the test queries — share the same in-memory database.
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(
        bind=engine,
        autoflush=False,
        expire_on_commit=False,
        future=True,
    )

    app = create_app("sqlite:///:memory:")

    def override_uow() -> Iterator[SqlAlchemyUnitOfWork]:
        with SqlAlchemyUnitOfWork(factory) as uow:
            yield uow

    app.dependency_overrides[get_uow] = override_uow

    with TestClient(app) as c:
        yield c


# ------------------------------------------------------------------
# POST /ingestions
# ------------------------------------------------------------------

def test_ingestion_returns_created_count(client: TestClient) -> None:
    response = client.post("/ingestions", json={"items": [_item_payload("ext-1")]})

    assert response.status_code == 200
    body = response.json()
    assert body["ingested"] == 1
    assert body["created"] == 1
    assert body["updated"] == 0


def test_ingestion_batch_counts_correctly(client: TestClient) -> None:
    client.post("/ingestions", json={"items": [_item_payload("ext-1")]})
    response = client.post(
        "/ingestions",
        json={"items": [_item_payload("ext-1", message="Updated"), _item_payload("ext-2")]},
    )

    body = response.json()
    assert body["ingested"] == 2
    assert body["created"] == 1
    assert body["updated"] == 1


def test_ingestion_empty_body_is_rejected(client: TestClient) -> None:
    response = client.post("/ingestions", json={"items": []})
    assert response.status_code == 422


# ------------------------------------------------------------------
# GET /requests
# ------------------------------------------------------------------

def test_batch_groups_same_patient_department_into_one_request(client: TestClient) -> None:
    response = client.post("/ingestions", json={"items": [
        _item_payload("ext-batch-1", patient_id="patient-ada", department="Primary"),
        _item_payload("ext-batch-2", patient_id="patient-ada", department="Primary"),
    ]})

    assert response.json()["created"] == 2  # created counts items, not requests

    # The real assertion: both items consolidate into a single request.
    data = client.get("/requests", params={"department": "Primary"}).json()
    assert len(data) == 1
    assert data[0]["open_item_count"] == 2


def test_open_requests_appear_for_correct_department(client: TestClient) -> None:
    client.post("/ingestions", json={"items": [
        _item_payload("ext-1", department="Primary"),
        _item_payload("ext-2", department="Radiology"),
    ]})

    response = client.get("/requests", params={"department": "Primary"})

    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["department"] == "Primary"


def test_response_shape_matches_contract(client: TestClient) -> None:
    client.post("/ingestions", json={"items": [
        _item_payload("ext-1", message="Refill needed", medications=["Atorvastatin"]),
    ]})

    data = client.get("/requests", params={"department": "Primary"}).json()
    row = data[0]

    assert isinstance(row["messages"], list)
    assert row["messages"] == ["Refill needed"]
    assert isinstance(row["medications"], list)
    assert row["medications"] == ["Atorvastatin"]
    assert isinstance(row["open_item_count"], int)


def test_closed_requests_excluded_by_default(client: TestClient) -> None:
    client.post("/ingestions", json={"items": [_item_payload("ext-1")]})
    client.post("/ingestions", json={"items": [_item_payload("ext-1", status="Closed")]})

    data = client.get("/requests", params={"department": "Primary"}).json()

    assert data == []


def test_closing_last_open_item_auto_closes_request(client: TestClient) -> None:
    # FR-5: closing the last open item auto-closes the request.
    client.post("/ingestions", json={"items": [
        _item_payload("ext-fr5-1", patient_id="patient-fr5", department="Primary"),
        _item_payload("ext-fr5-2", patient_id="patient-fr5", department="Primary"),
    ]})

    data = client.get("/requests", params={"department": "Primary"}).json()
    assert len(data) == 1, "expected one open request after ingesting two items"

    # Close the first item — the request must remain open because ext-fr5-2 is still open.
    client.post("/ingestions", json={"items": [
        _item_payload("ext-fr5-1", patient_id="patient-fr5", department="Primary", status="Closed"),
    ]})
    data = client.get("/requests", params={"department": "Primary"}).json()
    assert len(data) == 1, "request should still be open while ext-fr5-2 remains open"

    # Close the second (last) item — the request must now be auto-closed.
    client.post("/ingestions", json={"items": [
        _item_payload("ext-fr5-2", patient_id="patient-fr5", department="Primary", status="Closed"),
    ]})
    data = client.get("/requests", params={"department": "Primary"}).json()
    assert data == [], "request should be auto-closed when the last open item is closed"


def test_department_reassignment_moves_item_and_closes_empty_old_request(client: TestClient) -> None:
    # FR-6: reassigning an item's department moves it and closes the now-empty old request.
    client.post("/ingestions", json={"items": [
        _item_payload("ext-fr6", patient_id="patient-fr6", department="Dermatology"),
    ]})

    data = client.get("/requests", params={"department": "Dermatology"}).json()
    assert len(data) == 1, "expected one open Dermatology request after initial ingestion"

    # Re-ingest the same item under a different department.
    client.post("/ingestions", json={"items": [
        _item_payload("ext-fr6", patient_id="patient-fr6", department="Radiology", status="Open"),
    ]})

    dermatology_data = client.get("/requests", params={"department": "Dermatology"}).json()
    assert dermatology_data == [], "old Dermatology request should be closed after item moved away"

    radiology_data = client.get("/requests", params={"department": "Radiology"}).json()
    assert len(radiology_data) == 1, "item should now appear under a Radiology request"


# ------------------------------------------------------------------
# GET /requests/{id}
# ------------------------------------------------------------------

def test_request_detail_returns_audit_items(client: TestClient) -> None:
    client.post("/ingestions", json={"items": [_item_payload("ext-1")]})
    requests = client.get("/requests", params={"department": "Primary"}).json()
    request_id = requests[0]["id"]

    response = client.get(f"/requests/{request_id}")

    assert response.status_code == 200
    detail = response.json()
    assert detail["id"] == request_id
    assert len(detail["audit_items"]) == 1


def test_request_detail_404_for_unknown(client: TestClient) -> None:
    response = client.get("/requests/does-not-exist")
    assert response.status_code == 404


# ------------------------------------------------------------------
# GET /items/{external_item_id}
# ------------------------------------------------------------------

def test_item_audit_view_returns_item(client: TestClient) -> None:
    client.post("/ingestions", json={"items": [_item_payload("ext-audit")]})

    response = client.get("/items/ext-audit")

    assert response.status_code == 200
    assert response.json()["external_item_id"] == "ext-audit"


def test_item_audit_view_404_for_unknown(client: TestClient) -> None:
    response = client.get("/items/does-not-exist")
    assert response.status_code == 404


# ------------------------------------------------------------------
# Helpers
# ------------------------------------------------------------------

def _item_payload(
    external_item_id: str,
    *,
    patient_id: str = "patient-1",
    department: str = "Primary",
    status: str = "Open",
    message: str = "Please review",
    medications: list[str] | None = None,
) -> dict:
    return {
        "external_item_id": external_item_id,
        "patient_id": patient_id,
        "department": department,
        "status": status,
        "message": message,
        "medications": medications or [],
    }
