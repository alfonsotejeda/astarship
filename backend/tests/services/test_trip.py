"""Tests for the trip service."""

from datetime import date, timedelta

import pytest

from app.models.assignment import Assignment
from app.models.visit import Visit
from app.schemas.authorization import AuthorizationUpsert
from app.schemas.trip import TripRatingUpdate, TripVisitUpdate
from app.schemas.user import GuideCreate
from app.services import authorization as authorization_service
from app.services import trip as trip_service
from app.services import user as user_service


def _assign(db_session, scenario, tourist_id, assignment_date):
    """Assign the scenario itinerary to a tourist on a date."""
    assignment = Assignment(
        itinerary_id=scenario["itinerary_id"],
        tourist_id=tourist_id,
        assignment_date=assignment_date,
        admin_id=scenario["admin_id"],
    )
    db_session.add(assignment)
    db_session.commit()
    return assignment


def _visit(db_session, scenario, activity=0, **overrides):
    """Store a visit of the scenario assignment."""
    values = {
        "itinerary_id": scenario["itinerary_id"],
        "tourist_id": scenario["tourist_id"],
        "assignment_date": scenario["assignment_date"],
        "activity_id": scenario["activity_ids"][activity],
        "status": "done",
        "rating": 4,
        **overrides,
    }
    visit = Visit(**values)
    db_session.add(visit)
    db_session.commit()
    return visit


# list


def test_list_my_assignments_derives_status_dates_and_metrics(db_session, visit_scenario):
    today = date.today()
    _assign(db_session, visit_scenario, visit_scenario["tourist_id"], today)
    _assign(db_session, visit_scenario, visit_scenario["tourist_id"], today + timedelta(days=5))
    _assign(db_session, visit_scenario, visit_scenario["tourist_id"], today - timedelta(days=10))

    trips = trip_service.list_my_assignments(
        db_session, visit_scenario["tourist_id"], current_date=today
    )

    by_start = {trip["start_date"]: trip for trip in trips}
    assert by_start[today]["status"] == "in_progress"
    assert by_start[today + timedelta(days=5)]["status"] == "assigned"
    assert by_start[today - timedelta(days=10)]["status"] == "finished"
    assert by_start[visit_scenario["assignment_date"]]["status"] == "finished"
    assert by_start[today] == {
        "itinerary_id": visit_scenario["itinerary_id"],
        "package_name": "Andes",
        "guide_name": "Gil",
        "status": "in_progress",
        "start_date": today,
        "end_date": today,
        "days": 1,
        "activity_count": 2,
        "effort": {"low": 0, "medium": 0, "high": 2},
        "rating": None,
    }


def test_list_my_assignments_does_not_include_other_tourists(db_session, visit_scenario):
    assert trip_service.list_my_assignments(db_session, visit_scenario["stranger_id"]) == []


# detail


def test_get_my_assignment_returns_days_and_visit_state(db_session, visit_scenario):
    _visit(db_session, visit_scenario, rating=4)

    detail = trip_service.get_my_assignment(
        db_session,
        visit_scenario["tourist_id"],
        visit_scenario["itinerary_id"],
        current_date=visit_scenario["assignment_date"],
    )

    assert detail["package_name"] == "Andes"
    assert detail["comment"] is None
    assert len(detail["trip_days"]) == 1
    day = detail["trip_days"][0]
    assert day["date"] == visit_scenario["assignment_date"]
    assert [stop["activity_id"] for stop in day["stops"]] == visit_scenario["activity_ids"]
    assert day["stops"][0]["visit_status"] == "done"
    assert day["stops"][0]["rating"] == 4
    assert day["stops"][1]["visit_status"] is None


def test_get_my_assignment_rejects_another_tourist(db_session, visit_scenario):
    with pytest.raises(LookupError, match="Assignment"):
        trip_service.get_my_assignment(
            db_session, visit_scenario["stranger_id"], visit_scenario["itinerary_id"]
        )


def test_get_my_assignment_prefers_the_active_assignment(db_session, visit_scenario):
    today = date.today()
    _assign(db_session, visit_scenario, visit_scenario["tourist_id"], today)

    detail = trip_service.get_my_assignment(
        db_session, visit_scenario["tourist_id"], visit_scenario["itinerary_id"], current_date=today
    )

    assert detail["start_date"] == today
    assert detail["status"] == "in_progress"


# visits


def test_record_visit_marks_done_before_rating(db_session, visit_scenario):
    stop = trip_service.record_visit(
        db_session,
        visit_scenario["tourist_id"],
        visit_scenario["itinerary_id"],
        visit_scenario["activity_ids"][0],
        TripVisitUpdate(status="done", rating=None),
    )

    visit = db_session.get(
        Visit,
        (
            visit_scenario["itinerary_id"],
            visit_scenario["tourist_id"],
            visit_scenario["assignment_date"],
            visit_scenario["activity_ids"][0],
        ),
    )
    assert visit.status == "done"
    assert visit.rating is None
    assert stop["visit_status"] == "done"
    assert stop["rating"] is None


def test_record_visit_updates_an_existing_visit(db_session, visit_scenario):
    trip_service.record_visit(
        db_session,
        visit_scenario["tourist_id"],
        visit_scenario["itinerary_id"],
        visit_scenario["activity_ids"][0],
        TripVisitUpdate(status="done", rating=None),
    )

    stop = trip_service.record_visit(
        db_session,
        visit_scenario["tourist_id"],
        visit_scenario["itinerary_id"],
        visit_scenario["activity_ids"][0],
        TripVisitUpdate(status="done", rating=5),
    )

    assert stop["visit_status"] == "done"
    assert stop["rating"] == 5


def test_record_skipped_visit_clears_the_rating(db_session, visit_scenario):
    _visit(db_session, visit_scenario, rating=5)

    stop = trip_service.record_visit(
        db_session,
        visit_scenario["tourist_id"],
        visit_scenario["itinerary_id"],
        visit_scenario["activity_ids"][0],
        TripVisitUpdate(status="skipped", rating=5),
    )

    assert stop["visit_status"] == "skipped"
    assert stop["rating"] is None


def test_record_visit_clears_it_when_status_is_null(db_session, visit_scenario):
    _visit(db_session, visit_scenario)

    stop = trip_service.record_visit(
        db_session,
        visit_scenario["tourist_id"],
        visit_scenario["itinerary_id"],
        visit_scenario["activity_ids"][0],
        TripVisitUpdate(status=None),
    )

    assert stop["visit_status"] is None
    assert stop["rating"] is None
    assert (
        db_session.get(
            Visit,
            (
                visit_scenario["itinerary_id"],
                visit_scenario["tourist_id"],
                visit_scenario["assignment_date"],
                visit_scenario["activity_ids"][0],
            ),
        )
        is None
    )


def test_record_visit_requires_an_activity_of_the_itinerary(db_session, visit_scenario):
    with pytest.raises(LookupError, match="Composition"):
        trip_service.record_visit(
            db_session,
            visit_scenario["tourist_id"],
            visit_scenario["itinerary_id"],
            visit_scenario["outside_activity_id"],
            TripVisitUpdate(status="done", rating=None),
        )


def test_record_visit_rejects_another_tourist(db_session, visit_scenario):
    with pytest.raises(LookupError, match="Assignment"):
        trip_service.record_visit(
            db_session,
            visit_scenario["stranger_id"],
            visit_scenario["itinerary_id"],
            visit_scenario["activity_ids"][0],
            TripVisitUpdate(status="done", rating=None),
        )


# trip rating


def test_rate_trip_persists_the_rating_and_comment(db_session, visit_scenario):
    detail = trip_service.rate_trip(
        db_session,
        visit_scenario["tourist_id"],
        visit_scenario["itinerary_id"],
        TripRatingUpdate(rating=5, comment="  Great trip  "),
    )

    assert detail["status"] == "finished"
    assert detail["rating"] == 5
    assert detail["comment"] == "Great trip"


def test_rate_trip_rejects_a_trip_that_has_not_finished(db_session, visit_scenario):
    today = date.today()
    _assign(db_session, visit_scenario, visit_scenario["tourist_id"], today)

    with pytest.raises(ValueError, match="finished"):
        trip_service.rate_trip(
            db_session,
            visit_scenario["tourist_id"],
            visit_scenario["itinerary_id"],
            TripRatingUpdate(rating=5),
            current_date=today,
        )


def test_rate_trip_rejects_another_tourist(db_session, visit_scenario):
    with pytest.raises(LookupError, match="Assignment"):
        trip_service.rate_trip(
            db_session,
            visit_scenario["stranger_id"],
            visit_scenario["itinerary_id"],
            TripRatingUpdate(rating=5),
        )


# support guides


def _create_guide(db_session, name, email, specialty):
    return user_service.create_user(
        db_session,
        GuideCreate(
            name=name,
            role="guide",
            email=email,
            password="x",
            specialty=specialty,
        ),
    )


def test_support_guides_lists_the_other_authorized_guides(
    db_session, visit_scenario, itinerary_owners
):
    support = _create_guide(db_session, "Bea", "bea@example.com", "Nature")
    _create_guide(db_session, "Cleo", "cleo@example.com", "Art")
    authorization_service.create_authorization(
        db_session,
        itinerary_owners["package_id"],
        support.id,
        AuthorizationUpsert(can_validate=True),
    )

    guides = trip_service.list_support_guides(
        db_session, visit_scenario["tourist_id"], visit_scenario["itinerary_id"]
    )

    assert guides == [{"id": support.id, "name": "Bea", "specialty": "Nature"}]


def test_support_guides_rejects_another_tourist(db_session, visit_scenario):
    with pytest.raises(LookupError, match="Assignment"):
        trip_service.list_support_guides(
            db_session, visit_scenario["stranger_id"], visit_scenario["itinerary_id"]
        )
