"""Tests for the activity validation schemas."""

from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from app.models.activity_validation import ActivityValidation
from app.models.status import ValidationResult
from app.schemas.activity_validation import ActivityValidationCreate, ActivityValidationRead


def test_create_approved_without_observations():
    data = ActivityValidationCreate(result="approved")

    assert data.result is ValidationResult.APPROVED
    assert data.observations is None


def test_create_rejected_with_observations():
    data = ActivityValidationCreate(result="rejected", observations="Duplicate of #3")

    assert data.result is ValidationResult.REJECTED
    assert data.observations == "Duplicate of #3"


@pytest.mark.parametrize(
    "payload",
    [
        {"result": "rejected"},
        {"result": "rejected", "observations": ""},
        {"result": "rejected", "observations": "   "},
        {"result": "approved", "observations": 3},
        {"result": "pending"},
        {},
    ],
)
def test_create_rejects_invalid_payloads(payload):
    with pytest.raises(ValidationError):
        ActivityValidationCreate(**payload)


def test_read_from_model():
    validation = ActivityValidation(
        activity_id=1,
        admin_id=2,
        validation_date=datetime(2026, 1, 1, 10, 0, tzinfo=UTC),
        result=ValidationResult.REJECTED,
        observations="Duplicate",
    )

    data = ActivityValidationRead.model_validate(validation)

    assert data.model_dump() == {
        "activity_id": 1,
        "admin_id": 2,
        "validation_date": datetime(2026, 1, 1, 10, 0, tzinfo=UTC),
        "result": ValidationResult.REJECTED,
        "observations": "Duplicate",
    }
