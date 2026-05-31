from __future__ import annotations

import pytest

from app.domain.models import IncomingInboxItem, InboxItem, PatientRequest
from tests.factories import (
    make_inbox_item,
    make_incoming_inbox_item,
    make_patient_request,
)


@pytest.fixture
def incoming_inbox_item() -> IncomingInboxItem:
    return make_incoming_inbox_item()


@pytest.fixture
def inbox_item() -> InboxItem:
    return make_inbox_item()


@pytest.fixture
def patient_request() -> PatientRequest:
    return make_patient_request()
