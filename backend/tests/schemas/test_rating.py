"""Tests for the rating schemas."""

from datetime import date

import pytest
from pydantic import ValidationError

from app.models.status import AssignmentStatus
from app.schemas.rating import ActivityRating, MyActivityRating, TripRatings


def test_activity_rating_requires_all_fields():
    with pytest.raises(ValidationError):
        ActivityRating()

    with pytest.raises(ValidationError):
        ActivityRating(id="x", visit_date=date(2026, 3, 1))


def test_activity_rating_accepts_valid_data():
    rating = ActivityRating(
        id="v-1",
        visit_date=date(2026, 3, 1),
        tourist_name="Ada",
        package_id=1,
        package_name="Andes",
        itinerary_id=10,
        activity_id=5,
        activity_name="Museum",
        effort_level=3,
        rating=4,
        comment="Great",
        is_mine=True,
    )

    assert rating.id == "v-1"
    assert rating.visit_date == date(2026, 3, 1)
    assert rating.tourist_name == "Ada"
    assert rating.rating == 4
    assert rating.comment == "Great"
    assert rating.is_mine is True


def test_activity_rating_allows_none_comment():
    rating = ActivityRating(
        id="v-2",
        visit_date=date(2026, 3, 1),
        tourist_name="Ben",
        package_id=1,
        package_name="Andes",
        itinerary_id=10,
        activity_id=6,
        activity_name="Hike",
        effort_level=2,
        rating=2,
        comment=None,
        is_mine=False,
    )

    assert rating.comment is None


def test_my_activity_rating_requires_all_fields():
    with pytest.raises(ValidationError):
        MyActivityRating()

    mar = MyActivityRating(
        activity_id=5,
        activity_name="Museum",
        effort_level=3,
        rating=5,
        comment="Excellent",
    )

    assert mar.rating == 5


def test_trip_ratings_requires_all_fields():
    with pytest.raises(ValidationError):
        TripRatings()

    trip = TripRatings(
        itinerary_id=10,
        package_name="Andes",
        status=AssignmentStatus.FINISHED,
        start_date=date(2026, 3, 1),
        end_date=date(2026, 3, 5),
        overall=4.5,
        activities=[],
    )

    assert trip.overall == 4.5
    assert trip.activities == []


def test_trip_ratings_allows_none_overall():
    trip = TripRatings(
        itinerary_id=10,
        package_name="Andes",
        status=AssignmentStatus.ASSIGNED,
        start_date=date(2026, 3, 1),
        end_date=date(2026, 3, 5),
        overall=None,
        activities=[],
    )

    assert trip.overall is None
