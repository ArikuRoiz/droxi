from __future__ import annotations

from enum import StrEnum


class Department(StrEnum):
    DERMATOLOGY = "Dermatology"
    RADIOLOGY = "Radiology"
    PRIMARY = "Primary"


class ItemStatus(StrEnum):
    OPEN = "Open"
    CLOSED = "Closed"


class RequestStatus(StrEnum):
    OPEN = "Open"
    CLOSED = "Closed"

