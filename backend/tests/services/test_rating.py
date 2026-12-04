"""Tests for the ratings consulted by guides and tourists (RF-27/RF-28)."""

from datetime import date, time, timedelta

from app.models.assignment import Assignment
from app.models.itinerary import Itinerary
from app.models.itinerary_composition import ItineraryComposition
from app.models.status import AssignmentStatus
from app.schemas.authorization import AuthorizationUpsert
from app.schemas.itinerary import ItineraryCreate
from app.schemas.package import PackageCreate
from app.services import authorization as authorization_service
from app.services import itinerary as itinerary_service
from app.services import package as package_service
from app.services import rating as rating_service


def test_guide_sees_rated_visits_of_their_packages_newest_first(db_session, rating_scenario):
    """List only done and rated visits, dated by the itinerary day they fell on."""
    ratings = rating_service.list_guide_ratings(db_session, rating_scenario["guide_id"])

    assert [(r.activity_name, r.tourist_name, r.rating) for r in ratings] == [
        ("Hike", "Bob", 2),
        ("Museum", "Ada", 5),
    ]
    hike, museum = ratings
    assert hike.visit_date == date(2026, 3, 2)
    assert museum.visit_date == date(2026, 3, 1)
    assert museum.package_name == "Andes"
    assert museum.itinerary_id == rating_scenario["itinerary_id"]
    assert museum.comment == "Great"
    assert hike.comment is None
    assert museum.effort_level == 3


def test_guide_ratings_flag_the_activities_the_guide_registered(db_session, rating_scenario):
    """Mark as mine only the activities whose author is the guide asking."""
    ratings = rating_service.list_guide_ratings(db_session, rating_scenario["guide_id"])

    assert {r.activity_name: r.is_mine for r in ratings} == {"Museum": True, "Hike": False}


def test_guide_ratings_have_unique_ids(db_session, rating_scenario):
    """Give each visit an id built from its composite key."""
    ratings = rating_service.list_guide_ratings(db_session, rating_scenario["guide_id"])

    assert len({r.id for r in ratings}) == len(ratings)
    assert ratings[1].id == (
        f"{rating_scenario['itinerary_id']}-{rating_scenario['tourist_id']}-"
        f"2026-03-01-{rating_scenario['museum_id']}"
    )


def test_guide_without_access_to_the_package_sees_nothing(db_session, rating_scenario):
    """A guide that authored the activity but has no tie to the package sees no ratings."""
    assert rating_service.list_guide_ratings(db_session, rating_scenario["other_guide_id"]) == []


def test_guide_authorized_on_the_package_sees_its_ratings(db_session, rating_scenario):
    """An authorization on the package is enough, without guiding any itinerary of it."""
    package_id = db_session.get(Itinerary, rating_scenario["itinerary_id"]).package_id
    authorization_service.create_authorization(
        db_session,
        package_id,
        rating_scenario["other_guide_id"],
        AuthorizationUpsert(can_validate=True),
    )

    ratings = rating_service.list_guide_ratings(db_session, rating_scenario["other_guide_id"])

    assert {r.activity_name: r.is_mine for r in ratings} == {"Museum": False, "Hike": True}


def test_guide_authorized_on_another_package_sees_nothing(db_session, rating_scenario):
    """An authorization on a different package does not open the ratings of this one."""
    other_package = package_service.create_package(
        db_session,
        PackageCreate(name="Alps", destination="Swiss", admin_id=rating_scenario["admin_id"]),
    )
    authorization_service.create_authorization(
        db_session,
        other_package.id,
        rating_scenario["other_guide_id"],
        AuthorizationUpsert(can_generate=True),
    )

    assert rating_service.list_guide_ratings(db_session, rating_scenario["other_guide_id"]) == []


def test_tourist_ratings_are_grouped_by_trip_with_overall_mean(db_session, rating_scenario):
    """A finished trip lists its rated activities and their mean."""
    trips = rating_service.list_tourist_ratings(
        db_session, rating_scenario["tourist_id"], today=date(2026, 4, 1)
    )

    assert len(trips) == 1
    trip = trips[0]
    assert trip.itinerary_id == rating_scenario["itinerary_id"]
    assert trip.package_name == "Andes"
    assert trip.status == AssignmentStatus.FINISHED
    assert (trip.start_date, trip.end_date) == (date(2026, 3, 1), date(2026, 3, 2))
    assert trip.overall == 5.0
    assert [(a.activity_name, a.rating, a.comment) for a in trip.activities] == [
        ("Museum", 5, "Great")
    ]


def test_tourist_trip_in_progress_has_no_overall(db_session, rating_scenario):
    """Until the trip ends its overall rating stays null."""
    trips = rating_service.list_tourist_ratings(
        db_session, rating_scenario["tourist_id"], today=date(2026, 3, 2)
    )

    assert trips[0].status == AssignmentStatus.IN_PROGRESS
    assert trips[0].overall is None
    assert [a.activity_name for a in trips[0].activities] == ["Museum"]


def test_tourist_only_sees_their_own_ratings(db_session, rating_scenario):
    """Another tourist of the same trip gets only the visits they rated."""
    trips = rating_service.list_tourist_ratings(
        db_session, rating_scenario["other_tourist_id"], today=date(2026, 4, 1)
    )

    assert [(a.activity_name, a.rating) for a in trips[0].activities] == [("Hike", 2)]
    assert trips[0].overall == 2.0


def test_tourist_trips_not_started_are_left_out(db_session, rating_scenario):
    """A trip that starts after today does not appear."""
    trips = rating_service.list_tourist_ratings(
        db_session, rating_scenario["tourist_id"], today=date(2026, 2, 28)
    )

    assert trips == []


def test_tourist_trips_are_newest_first_and_kept_apart(
    db_session, rating_scenario, itinerary_owners
):
    """Each trip is its own group, and the most recent one comes first."""
    later = itinerary_service.create_itinerary(
        db_session,
        ItineraryCreate(creation_date=date(2026, 1, 1), activity_count=1, **itinerary_owners),
    )
    db_session.add(
        ItineraryComposition(
            itinerary_id=later.id,
            activity_id=rating_scenario["museum_id"],
            order=1,
            day=1,
            start_time=time(9, 0),
        )
    )
    db_session.add(
        Assignment(
            itinerary_id=later.id,
            tourist_id=rating_scenario["tourist_id"],
            assignment_date=rating_scenario["assignment_date"] + timedelta(days=10),
            admin_id=rating_scenario["admin_id"],
        )
    )
    db_session.commit()

    trips = rating_service.list_tourist_ratings(
        db_session, rating_scenario["tourist_id"], today=date(2026, 4, 1)
    )

    assert [trip.itinerary_id for trip in trips] == [later.id, rating_scenario["itinerary_id"]]
    assert trips[0].activities == []
    assert trips[0].overall is None
    assert trips[0].end_date == date(2026, 3, 11)


def test_tourist_without_trips_gets_an_empty_list(db_session, rating_scenario):
    """A tourist with no assignments has no ratings."""
    assert rating_service.list_tourist_ratings(db_session, rating_scenario["stranger_id"]) == []
