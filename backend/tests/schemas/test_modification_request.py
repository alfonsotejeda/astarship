"""Tests for the ModificationRequest schemas."""

from datetime import date, datetime

import pytest
from pydantic import ValidationError

from app.models.status import ModificationRequestStatus
from app.schemas.modification_request import (
    ModificationRequestAsk,
    ModificationRequestCreate,
    ModificationRequestDetail,
    ModificationRequestRead,
    ModificationRequestUpdate,
    SupportGuideRead,
)


def test_create_requires_description_and_assignment_date():
    with pytest.raises(ValidationError):
        ModificationRequestCreate()

    with pytest.raises(ValidationError):
        ModificationRequestCreate(description="Change route")


def test_create_accepts_valid_data():
    mrc = ModificationRequestCreate(
        description="Change the route",
        assignment_date=date(2026, 3, 1),
    )

    assert mrc.description == "Change the route"
    assert mrc.assignment_date == date(2026, 3, 1)
    assert mrc.guide_id is None
    assert mrc.request_date is not None


def test_create_strips_description():
    mrc = ModificationRequestCreate(
        description="  Change the route  ",
        assignment_date=date(2026, 3, 1),
    )

    assert mrc.description == "Change the route"


def test_create_rejects_blank_description():
    with pytest.raises(ValidationError, match="blank"):
        ModificationRequestCreate(
            description="   ",
            assignment_date=date(2026, 3, 1),
        )


def test_ask_requires_itinerary_id_and_description():
    with pytest.raises(ValidationError):
        ModificationRequestAsk()

    with pytest.raises(ValidationError):
        ModificationRequestAsk(itinerary_id=1)


def test_ask_accepts_valid_data():
    ask = ModificationRequestAsk(
        itinerary_id=1,
        activity_ids=[1, 2],
        description="Change the route",
        support_guide_id=3,
    )

    assert ask.itinerary_id == 1
    assert ask.activity_ids == [1, 2]
    assert ask.support_guide_id == 3


def test_ask_defaults_activity_ids_to_empty():
    ask = ModificationRequestAsk(
        itinerary_id=1,
        description="Change the route",
    )

    assert ask.activity_ids == []
    assert ask.support_guide_id is None


def test_update_allows_partial_fields():
    upd = ModificationRequestUpdate(status=ModificationRequestStatus.RESOLVED)

    assert upd.status is ModificationRequestStatus.RESOLVED
    assert upd.description is None
    assert upd.result is None
    assert upd.new_itinerary_id is None
    assert upd.notify_tourist is True


def test_update_strips_description_and_result():
    upd = ModificationRequestUpdate(
        description="  Updated  ",
        result="  Approved  ",
    )

    assert upd.description == "Updated"
    assert upd.result == "Approved"


def test_update_rejects_blank_description():
    with pytest.raises(ValidationError, match="blank"):
        ModificationRequestUpdate(description="   ")


def test_update_empty_is_valid():
    upd = ModificationRequestUpdate()

    assert upd.model_dump(exclude_unset=True) == {}


def test_read_requires_all_fields():
    with pytest.raises(ValidationError):
        ModificationRequestRead()

    mr = ModificationRequestRead(
        itinerary_id=1,
        tourist_id=2,
        guide_id=3,
        assignment_date=date(2026, 3, 1),
        description="Change route",
        status=ModificationRequestStatus.REQUESTED,
        result=None,
        request_date=datetime(2026, 3, 2, 10, 0),
    )

    assert mr.status is ModificationRequestStatus.REQUESTED
    assert mr.result is None


def test_detail_requires_all_fields():
    with pytest.raises(ValidationError):
        ModificationRequestDetail()

    md = ModificationRequestDetail(
        id=1,
        itinerary_id=1,
        package_id=1,
        package_name="Andes",
        tourist_id=2,
        tourist_name="Ada",
        group_name="Alpha",
        guide_name="Gil",
        support_guide_name=None,
        is_support=False,
        request_date=datetime(2026, 3, 2, 10, 0),
        description="Change route",
        status=ModificationRequestStatus.REQUESTED,
        result=None,
        new_itinerary_id=None,
        activity_names=["Museum", "Hike"],
    )

    assert md.activity_names == ["Museum", "Hike"]


def test_support_guide_read_requires_fields():
    with pytest.raises(ValidationError):
        SupportGuideRead()

    sg = SupportGuideRead(id=3, name="Hugo", specialty="Nature")

    assert sg.id == 3
    assert sg.specialty == "Nature"
