# Clinic Inbox

Prototype take-home assignment for ingesting clinic inbox items and grouping
them into doctor-facing patient requests.

## Project Shape

- `backend/`: Python FastAPI backend.
- `frontend/`: Angular dashboard.
- `sample_data/`: Demo ingestion payloads.
- `DESIGN.md`: Architecture and trade-offs.
- `TASK_BREAKDOWN.md`: Implementation plan and task ownership.

## Backend

Planned stack:

- Python 3.11+
- FastAPI
- SQLAlchemy
- SQLite
- pytest

Run commands will be finalized after backend implementation lands.

## Frontend

Planned stack:

- Angular
- TypeScript

Run commands will be finalized after frontend scaffold lands.

## Production Notes

This is intentionally a prototype. Production would need authentication,
authorization, PHI-safe logging, encryption, durable ingestion retries,
observability, and stronger concurrency controls.

