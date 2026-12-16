"""Tests for the ActivityDuplicateDismissal model."""

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.models.activity_duplicate_dismissal import ActivityDuplicateDismissal
from app.schemas.activity import ActivityCreate
from app.schemas.activity_type import ActivityTypeCreate
from app.schemas.attraction import AttractionCreate
from app.schemas.category import CategoryCreate
from app.schemas.user import GuideCreate
from app.services import activity as activity_service
from app.services import activity_type as activity_type_service
from app.services import attraction as attraction_service
from app.services import category as category_service
from app.services import user as user_service


@pytest.fixture
def activities(db_session):
    """Two stored activities of the same attraction, the first with the smaller id."""
    category = category_service.create_category(db_session, CategoryCreate(name="Adventure"))
    activity_type_service.create_activity_type(
        db_session, ActivityTypeCreate(code="HIKE", name="Hiking")
    )
    guide = user_service.create_user(
        db_session,
        GuideCreate(
            name="Gil", role="guide", email="gil@example.com", password="x", specialty="History"
        ),
    )
    attraction = attraction_service.create_attraction(
        db_session,
        AttractionCreate(name="Malecón", address="Av. 1", latitude=23.14, longitude=-82.36),
    )
    refs = {
        "activity_type_code": "HIKE",
        "category_id": category.id,
        "attraction_id": attraction.id,
    }
    return [
        activity_service.create_activity(
            db_session,
            ActivityCreate(name=name, effort_level=3, duration=90, **refs),
            guide.id,
        )
        for name in ("Tour", "Tour 2")
    ]


def _count(db_session):
    return db_session.scalar(select(func.count()).select_from(ActivityDuplicateDismissal))


def test_a_dismissed_pair_is_stored_with_its_date(db_session, activities):
    first, second = activities
    dismissal = ActivityDuplicateDismissal(
        first_activity_id=first.id, second_activity_id=second.id
    )
    db_session.add(dismissal)
    db_session.commit()

    assert dismissal.dismissed_date is not None


def test_the_first_id_must_be_smaller_than_the_second(db_session, activities):
    first, second = activities
    db_session.add(
        ActivityDuplicateDismissal(first_activity_id=second.id, second_activity_id=first.id)
    )

    with pytest.raises(IntegrityError):
        db_session.commit()


def test_a_pair_cannot_be_dismissed_twice(db_session, activities):
    first, second = activities
    db_session.add(
        ActivityDuplicateDismissal(first_activity_id=first.id, second_activity_id=second.id)
    )
    db_session.commit()
    db_session.add(
        ActivityDuplicateDismissal(first_activity_id=first.id, second_activity_id=second.id)
    )

    with pytest.raises(IntegrityError):
        db_session.commit()


def test_both_activities_must_exist(db_session, activities):
    first, _ = activities
    db_session.add(
        ActivityDuplicateDismissal(first_activity_id=first.id, second_activity_id=999)
    )

    with pytest.raises(IntegrityError):
        db_session.commit()


def test_deleting_an_activity_removes_its_dismissed_pairs(db_session, activities):
    first, second = activities
    db_session.add(
        ActivityDuplicateDismissal(first_activity_id=first.id, second_activity_id=second.id)
    )
    db_session.commit()

    activity_service.delete_activity(db_session, second)

    assert _count(db_session) == 0
