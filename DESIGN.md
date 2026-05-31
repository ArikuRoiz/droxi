# Clinic Inbox - Design

## Problem

Build a prototype system that ingests mutable clinic inbox items from an external
system and presents doctors with one active patient request per patient and
department, while preserving closed items and closed requests for audit/history.

## Functional Requirements

- FR-1: The system can ingest a batch of inbox items from an external source.
- FR-2: The system can create or update inbox item records using stable external
  item IDs.
- FR-3: The system groups open inbox items into patient requests by
  `patient_id + department`.
- FR-4: The system removes closed item content from active request views while
  preserving the closed item for audit.
- FR-5: The system automatically closes a request when it has no open items left.
- FR-6: The system handles department reassignment by moving an item from the old
  request group to the new request group.
- FR-7: Doctors can list open patient requests for a selected department through
  the API and Angular dashboard.

## Non-Functional Requirements

| Axis | Prototype Target |
|---|---|
| Latency | API reads under 200ms locally for typical department request lists |
| Throughput | Support manual/demo ingestion batches of 10-1,000 items |
| Data volume | Comfortable with 100K inbox items in SQLite for the prototype |
| Consistency | Strong consistency within a single ingestion transaction |
| Durability | No loss of ingested item history after a successful transaction |
| Availability | Single-process local prototype; no HA requirement |
| Security | No real PHI, auth, or production secrets in prototype data |
| Live updates | Dashboard refreshes within 2-5 seconds of backend changes |

## Assumptions

- The external system provides a stable `external_item_id` for every inbox item.
- A later batch is authoritative for fields included in that item payload.
- Processing the same batch twice should be idempotent.
- Departments are limited to `Dermatology`, `Radiology`, and `Primary`.
- Status values are limited to `Open` and `Closed`.
- Closed inbox items are preserved for audit, but their message and medication
  content is excluded from open request views.
- If a new open item arrives for a patient and department after a previous
  request was closed, the system creates a new request rather than reopening the
  historical request.
- Prototype users are internal clinic staff, so authentication is documented as
  a production requirement rather than implemented.

## Entities

```mermaid
erDiagram
    PatientRequest ||--o{ InboxItem : groups

    PatientRequest {
        string id PK
        string patient_id
        string department
        string status
        datetime opened_at
        datetime closed_at
        datetime updated_at
    }

    InboxItem {
        string id PK
        string external_item_id UK
        string patient_id
        string department
        string status
        string message
        json medications
        string request_id FK
        datetime received_at
        datetime updated_at
        datetime closed_at
    }
```

### Entity Notes

- `InboxItem` is the audit source for external items.
- `PatientRequest` is the doctor-facing workflow object.
- One `PatientRequest` has many `InboxItem` records.
- An open `InboxItem` belongs to the current open request for its
  `patient_id + department`.
- A closed `InboxItem` remains associated with the request it last belonged to.

## Architecture

```mermaid
flowchart LR
    External[External Inbox System] -->|batch payload| API[FastAPI Backend]
    API --> Ingestion[Ingestion Service]
    Ingestion --> DB[(SQLite)]
    API --> ReadModel[Request Query Service]
    ReadModel --> DB
    Angular[Angular Dashboard] -->|poll /requests?department=...| API
```

### Ingestion Flow

1. Backend receives a batch of inbox item payloads.
2. For each payload, the ingestion service looks up the existing item by
   `external_item_id`.
3. The service updates the item fields from the latest payload.
4. If the item's department changed, the old request is re-evaluated and the item
   is assigned to the appropriate request for the new department.
5. If the item is open, it is attached to the current open request for
   `patient_id + department`, creating one if needed.
6. If the item is closed, its content is excluded from active views and its
   current request is re-evaluated.
7. Any request with zero open items is marked closed.
8. All changes in one batch are committed in one transaction.

### Read Flow

1. Angular selects a department.
2. Dashboard calls `GET /requests?department=Primary&status=Open`.
3. Backend returns open requests for that department.
4. Each request includes its currently open items, consolidated messages, and
   medications.
5. Dashboard polls every few seconds for prototype live updates.

## API Design

### `POST /ingestions`

Ingest a batch of inbox items.

```json
{
  "items": [
    {
      "external_item_id": "item-001",
      "patient_id": "patient-123",
      "department": "Primary",
      "status": "Open",
      "message": "I need a refill",
      "medications": ["Atorvastatin"]
    }
  ]
}
```

Response:

```json
{
  "ingested": 1,
  "created": 1,
  "updated": 0,
  "closed_requests": 0
}
```

### `GET /requests`

List patient requests, filtered by department and status.

Example:

```text
GET /requests?department=Primary&status=Open
```

Response:

```json
[
  {
    "id": "request-001",
    "patient_id": "patient-123",
    "department": "Primary",
    "status": "Open",
    "open_item_count": 2,
    "messages": ["I need a refill", "Can I take it at night?"],
    "medications": ["Atorvastatin"],
    "updated_at": "2026-05-31T13:00:00Z"
  }
]
```

### `GET /requests/{request_id}`

Return one request with open items and historical closed items.

### `GET /items/{external_item_id}`

Return an inbox item audit view.

## Data Stores & Why

- SQLite is enough for the prototype because the assignment values grouping
  correctness over production infrastructure.
- Relational storage fits the access patterns: items belong to requests,
  requests are filtered by department/status, and ingestion requires transactional
  updates across related records.
- In production, PostgreSQL would be the natural next step because it preserves
  the same relational model while adding stronger concurrency, indexing,
  migrations, backup, and operational tooling.

## Scale Math

Prototype assumptions:

- Clinic network has 100 doctors.
- Each doctor reviews 50-100 requests/day.
- Incoming volume is about 5,000-10,000 inbox items/day.
- Peak ingestion batch size is 1,000 items.
- Dashboard traffic is low: 100 doctors polling every 5 seconds is about
  20 requests/second.

Storage estimate:

- 10,000 items/day * 2 KB/item = 20 MB/day.
- 20 MB/day * 365 = about 7.3 GB/year before indexes.
- With indexes and request records, a production system should plan for roughly
  15-25 GB/year at this scale.

SQLite is acceptable for a local prototype. For production, PostgreSQL with
indexes on `(external_item_id)`, `(patient_id, department, status)`, and
`(department, status, updated_at)` would be the safer baseline.

## Trade-Offs

- Chose a modular monolith over microservices because the domain is small and
  transactional correctness matters more than independent scaling.
- Chose polling over WebSockets because the assignment asks for live updates but
  not sub-second collaboration. Polling is simple, reliable, and easy to review.
- Chose to store request lifecycle state instead of deriving everything from
  items because closed requests must remain explicit medical history.
- Chose to derive active request content from open items because duplicating
  message/medication content onto requests risks stale data after item updates.
- Accepted limitation: the prototype does not implement authentication,
  authorization, PHI encryption, external system retries, or multi-worker
  ingestion locking.

## Stress Test

- Bottleneck: repeated dashboard polling will first pressure the request-list
  query. Production should add pagination, proper indexes, and possibly SSE.
- Failure mode: if ingestion crashes mid-batch, partial updates could corrupt
  grouping. The ingestion service should use a single transaction per batch.
- Failure mode: two ingestion workers processing the same item concurrently could
  race. Production should use database row locks or an ingestion queue.
- Invariant leak: "one open request per `patient_id + department`" is enforced
  only in application code (`find_open_by_group` then create). Two concurrent
  batches for the same patient can both observe "no open request" and each create
  one, producing duplicate open requests. See Production Gaps for the database-level
  fix.
- Edge case: department reassignment can leave the old request open incorrectly
  if it is not re-evaluated after the move. This requires a dedicated test.
- Edge case: a new item after a closed request could accidentally reopen history.
  The intended behavior is to create a new request instance.
- Recovery: because inbox items are keyed by stable external IDs, failed batches
  can be retried idempotently.

## Test Strategy

- Unit tests for grouping behavior in the ingestion service.
- Unit tests for item updates, item closure, request closure, and department
  reassignment.
- API tests for ingestion and request listing.
- One frontend smoke test is optional; backend rule coverage is higher value for
  this assignment.

## Production Gaps

- Authentication and role-based authorization for doctors and departments.
- PHI-safe logging, encryption at rest, and audit access controls.
- Durable ingestion pipeline with retries and dead-letter handling.
- External event ordering guarantees or version numbers.
- Pagination and search for request history.
- Observability: metrics, structured logs, tracing, and alerting.
- Database migrations and seed/demo data management.
- Deployment configuration and environment-specific settings.
- Database-enforced grouping invariant. The prototype guarantees "one open
  request per `patient_id + department`" in application logic, which is safe for
  single-process ingestion but races under concurrency. The production fix is a
  partial unique index that pushes the invariant into the database:

  ```sql
  CREATE UNIQUE INDEX uq_one_open_request_per_group
      ON patient_requests (patient_id, department)
      WHERE status = 'Open';
  ```

  PostgreSQL supports partial indexes directly. With this in place a duplicate
  concurrent insert fails loudly with a unique-violation the ingestion worker can
  catch and retry, rather than silently creating a second open request that two
  doctors might both pick up. This converts a correctness assumption into an
  enforced constraint — the safer default once more than one ingestion worker
  exists.

## Open Questions

- Does the external system provide item version numbers or timestamps for
  ordering stale updates?
- Should medication changes preserve previous values in a separate audit event
  table, or is the final item state enough for the prototype?
- When a request closes and another item later arrives for the same patient and
  department, should the old request reopen or should a new request be created?
- Should doctors see patient names, or are patient IDs enough for the prototype?
- Should closed requests be visible in the Angular dashboard or only through the
  API?

