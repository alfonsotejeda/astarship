"""Tests for the report service."""

from collections import Counter
from datetime import date, datetime, time

import pytest

from app.models.assignment import Assignment
from app.models.itinerary_composition import ItineraryComposition
from app.models.membership import Membership
from app.models.modification_request import ModificationRequest
from app.models.status import ItineraryStatus
from app.models.travel_group import TravelGroup
from app.models.visit import Visit
from app.schemas.activity_type import ActivityTypeCreate
from app.schemas.category import CategoryCreate
from app.schemas.itinerary import ItineraryCreate
from app.schemas.package import PackageCreate
from app.schemas.proportion_category import ProportionCategoryCreate
from app.schemas.proportion_type import ProportionTypeCreate
from app.schemas.report import (
    EffortLevel,
    Rc1SortColumn,
    Rc2SortColumn,
    Rc3SortColumn,
    Rc4SortColumn,
    Rc5Set,
    Rc5SortColumn,
    Rc6AbandonmentSortColumn,
    Rc6RequesterSortColumn,
    Rc6ScatterPoint,
    SortOrder,
)
from app.schemas.user import GuideCreate, TouristCreate
from app.services import activity_type as activity_type_service
from app.services import category as category_service
from app.services import itinerary as itinerary_service
from app.services import package as package_service
from app.services import proportion_category as proportion_category_service
from app.services import proportion_type as proportion_type_service
from app.services import report as report_service
from app.services import user as user_service


@pytest.fixture
def rc1_data(db_session, itinerary_owners):
    """Two packages and two guides with three itineraries; the first one has parameters."""
    andes_id, gil_id = itinerary_owners["package_id"], itinerary_owners["guide_id"]
    admin_id = package_service.get_package(db_session, andes_id).admin_id
    alps_id = package_service.create_package(
        db_session, PackageCreate(name="Alps", destination="Swiss", admin_id=admin_id)
    ).id
    ana_id = user_service.create_user(
        db_session,
        GuideCreate(
            name="Ana", role="guide", email="ana@example.com", password="x", specialty="Nature"
        ),
    ).id

    def create(package_id, guide_id, creation_date, activity_count, status=None) -> int:
        itinerary = itinerary_service.create_itinerary(
            db_session,
            ItineraryCreate(
                creation_date=creation_date,
                activity_count=activity_count,
                package_id=package_id,
                guide_id=guide_id,
            ),
        )
        if status is not None:
            itinerary.status = status
            db_session.commit()
        return itinerary.id

    first = create(andes_id, gil_id, date(2026, 1, 10), 4)
    second = create(andes_id, ana_id, date(2026, 2, 10), 6, ItineraryStatus.APPROVED)
    third = create(alps_id, gil_id, date(2026, 3, 10), 5, ItineraryStatus.APPROVED)

    activity_type_service.create_activity_type(
        db_session, ActivityTypeCreate(code="hike", name="Hiking")
    )
    category = category_service.create_category(db_session, CategoryCreate(name="Nature"))
    proportion_type_service.create_proportion_type(
        db_session, first, "hike", ProportionTypeCreate(value=50)
    )
    proportion_category_service.create_proportion_category(
        db_session, first, category.id, ProportionCategoryCreate(value=25)
    )
    return {
        "andes_id": andes_id,
        "alps_id": alps_id,
        "gil_id": gil_id,
        "ana_id": ana_id,
        "category_id": category.id,
        "itineraries": [first, second, third],
    }


def test_rc1_returns_creator_date_and_parameters(db_session, rc1_data):
    report = report_service.rc1_generated_itineraries(db_session)

    first = next(row for row in report.rows if row.id == rc1_data["itineraries"][0])
    assert first.creator == "Gil"
    assert first.package_name == "Andes"
    assert first.creation_date == date(2026, 1, 10)
    assert first.status is ItineraryStatus.PENDING
    assert first.activity_count == 4
    assert [
        (p.activity_type_code, p.activity_type_name, p.value) for p in first.proportion_types
    ] == [("hike", "Hiking", 50)]
    assert [(p.category_id, p.category_name, p.value) for p in first.proportion_categories] == [
        (rc1_data["category_id"], "Nature", 25)
    ]


def test_rc1_returns_no_parameters_when_none_were_used(db_session, rc1_data):
    report = report_service.rc1_generated_itineraries(db_session)

    second = next(row for row in report.rows if row.id == rc1_data["itineraries"][1])
    assert second.proportion_types == []
    assert second.proportion_categories == []


def test_rc1_sorts_by_creation_date_descending_by_default(db_session, rc1_data):
    report = report_service.rc1_generated_itineraries(db_session)

    assert [row.id for row in report.rows] == rc1_data["itineraries"][::-1]


def test_rc1_sorts_by_the_requested_column(db_session, rc1_data):
    report = report_service.rc1_generated_itineraries(
        db_session, sort=Rc1SortColumn.CREATOR, order=SortOrder.ASC
    )

    assert [row.creator for row in report.rows] == ["Ana", "Gil", "Gil"]


def test_rc1_filters_by_package(db_session, rc1_data):
    report = report_service.rc1_generated_itineraries(db_session, package_id=rc1_data["alps_id"])

    assert [row.id for row in report.rows] == [rc1_data["itineraries"][2]]


def test_rc1_filters_by_date_range(db_session, rc1_data):
    report = report_service.rc1_generated_itineraries(
        db_session, date_from=date(2026, 2, 1), date_to=date(2026, 2, 28)
    )

    assert [row.id for row in report.rows] == [rc1_data["itineraries"][1]]


def test_rc1_chart_counts_itineraries_by_creator_and_status(db_session, rc1_data):
    report = report_service.rc1_generated_itineraries(db_session)

    assert [(p.creator, p.status, p.count) for p in report.chart] == [
        ("Ana", ItineraryStatus.APPROVED, 1),
        ("Gil", ItineraryStatus.APPROVED, 1),
        ("Gil", ItineraryStatus.PENDING, 1),
    ]


def test_rc1_chart_uses_the_same_filters(db_session, rc1_data):
    report = report_service.rc1_generated_itineraries(db_session, package_id=rc1_data["andes_id"])

    assert [(p.guide_id, p.status, p.count) for p in report.chart] == [
        (rc1_data["ana_id"], ItineraryStatus.APPROVED, 1),
        (rc1_data["gil_id"], ItineraryStatus.PENDING, 1),
    ]


def test_rc1_is_empty_without_itineraries(db_session):
    report = report_service.rc1_generated_itineraries(db_session)

    assert report.rows == []
    assert report.chart == []


def test_rc2_counts_uses_of_approved_itineraries_only(db_session, rc2_data):
    report = report_service.rc2_most_used_activities(db_session)

    assert [(row.activity_name, row.effort, row.uses, row.percentage) for row in report.rows] == [
        ("Peak", EffortLevel.HIGH, 3, pytest.approx(3 / 7 * 100)),
        ("Forest", EffortLevel.MEDIUM, 2, pytest.approx(2 / 7 * 100)),
        ("River", EffortLevel.LOW, 2, pytest.approx(2 / 7 * 100)),
    ]


def test_rc2_returns_activity_details(db_session, rc2_data):
    report = report_service.rc2_most_used_activities(db_session)

    peak = next(row for row in report.rows if row.activity_id == rc2_data["peak_id"])
    river = next(row for row in report.rows if row.activity_id == rc2_data["river_id"])
    assert (peak.activity_name, peak.activity_type_code, peak.activity_type_name) == (
        "Peak",
        "hike",
        "Hike",
    )
    assert peak.category_id == rc2_data["hiking_category_id"]
    assert peak.category_name == "Hiking routes"
    assert (river.activity_type_code, river.activity_type_name, river.category_name) == (
        "boat",
        "Boat",
        "Water",
    )


def test_rc2_sorts_by_uses_descending_by_default(db_session, rc2_data):
    report = report_service.rc2_most_used_activities(db_session)

    assert [row.activity_name for row in report.rows] == ["Peak", "Forest", "River"]


@pytest.mark.parametrize(
    ("sort", "order", "expected"),
    [
        (Rc2SortColumn.ACTIVITY_NAME, SortOrder.ASC, ["Forest", "Peak", "River"]),
        (Rc2SortColumn.CATEGORY, SortOrder.ASC, ["Peak", "Forest", "River"]),
        (Rc2SortColumn.ACTIVITY_TYPE, SortOrder.ASC, ["River", "Peak", "Forest"]),
        (Rc2SortColumn.EFFORT, SortOrder.ASC, ["River", "Forest", "Peak"]),
        (Rc2SortColumn.USES, SortOrder.ASC, ["Forest", "River", "Peak"]),
        (Rc2SortColumn.PERCENTAGE, SortOrder.DESC, ["Peak", "Forest", "River"]),
    ],
)
def test_rc2_sorts_by_the_requested_column(db_session, rc2_data, sort, order, expected):
    report = report_service.rc2_most_used_activities(db_session, sort=sort, order=order)

    assert [row.activity_name for row in report.rows] == expected


def test_rc2_filters_by_package(db_session, rc2_data):
    report = report_service.rc2_most_used_activities(db_session, package_id=rc2_data["andes_id"])

    assert [(row.activity_name, row.uses) for row in report.rows] == [
        ("Peak", 3),
        ("Forest", 2),
        ("River", 1),
    ]
    assert report.summary.final_itineraries == 3
    assert report.summary.total_uses == 6


def test_rc2_filters_by_date_range(db_session, rc2_data):
    report = report_service.rc2_most_used_activities(
        db_session, date_from=date(2026, 2, 1), date_to=date(2026, 2, 28)
    )

    assert [(row.activity_name, row.uses) for row in report.rows] == [
        ("Peak", 1),
        ("River", 1),
    ]
    assert report.summary.final_itineraries == 1


def test_rc2_chart_stacks_uses_by_category_and_effort(db_session, rc2_data):
    report = report_service.rc2_most_used_activities(db_session)

    assert [(point.category, point.low, point.medium, point.high) for point in report.chart] == [
        ("Hiking routes", 0, 2, 3),
        ("Water", 2, 0, 0),
    ]


def test_rc2_chart_uses_the_same_filters(db_session, rc2_data):
    report = report_service.rc2_most_used_activities(db_session, package_id=rc2_data["alps_id"])

    assert [(point.category, point.low, point.medium, point.high) for point in report.chart] == [
        ("Water", 1, 0, 0)
    ]


def test_rc2_summarizes_final_itineraries_and_high_effort(db_session, rc2_data):
    report = report_service.rc2_most_used_activities(db_session)

    assert report.summary.model_dump() == {
        "final_itineraries": 4,
        "distinct_activities": 3,
        "total_uses": 7,
        "high_effort_uses": 3,
    }


def test_rc2_is_empty_without_final_itineraries(db_session):
    report = report_service.rc2_most_used_activities(db_session)

    assert report.rows == []
    assert report.chart == []
    assert report.summary.model_dump() == {
        "final_itineraries": 0,
        "distinct_activities": 0,
        "total_uses": 0,
        "high_effort_uses": 0,
    }


def test_rc4_groups_visits_by_activity_with_experience_rates(db_session, rc4_data):
    report = report_service.rc4_tourist_experience(db_session)

    assert [(row.id, row.effort, row.visits) for row in report.rows] == [
        (rc4_data["activities"]["Canyon"], EffortLevel.LOW, 3),
        (rc4_data["activities"]["Museum"], EffortLevel.MEDIUM, 3),
        (rc4_data["activities"]["Peak"], EffortLevel.HIGH, 2),
    ]
    canyon, museum, peak = report.rows
    assert (canyon.completed, canyon.rating, canyon.satisfaction, canyon.abandonment) == (
        3,
        pytest.approx(14 / 3),
        pytest.approx(100),
        0,
    )
    assert (museum.completed, museum.rating, museum.satisfaction, museum.abandonment) == (
        1,
        3,
        0,
        pytest.approx(200 / 3),
    )
    assert (peak.completed, peak.rating, peak.satisfaction, peak.abandonment) == (
        1,
        2,
        0,
        50,
    )


def test_rc4_chart_has_one_point_per_effort_band(db_session, rc4_data):
    report = report_service.rc4_tourist_experience(db_session)

    assert [(point.effort, point.label) for point in report.chart] == [
        (EffortLevel.LOW, "Bajo"),
        (EffortLevel.MEDIUM, "Medio"),
        (EffortLevel.HIGH, "Alto"),
    ]
    assert (report.chart[0].satisfaction, report.chart[0].abandonment) == (
        pytest.approx(100),
        0,
    )
    assert (report.chart[1].satisfaction, report.chart[1].abandonment) == (
        0,
        pytest.approx(200 / 3),
    )
    assert (report.chart[2].satisfaction, report.chart[2].abandonment) == (0, 50)


def test_rc4_summary_totals_the_whole_report(db_session, rc4_data):
    summary = report_service.rc4_tourist_experience(db_session).summary

    assert (summary.visits, summary.completed, summary.skipped, summary.rated) == (8, 5, 3, 5)
    assert summary.tourists == 3
    assert summary.rating == pytest.approx(19 / 5)
    assert summary.satisfaction == pytest.approx(3 / 8 * 100)
    assert summary.abandonment == pytest.approx(3 / 8 * 100)


def test_rc4_returns_filter_options(db_session, rc4_data):
    report = report_service.rc4_tourist_experience(db_session)

    assert [(item.id, item.package_name) for item in report.itineraries] == [
        (rc4_data["itineraries"][1], "Andes"),
        (rc4_data["itineraries"][0], "Andes"),
    ]
    assert [(item.id, item.name) for item in report.groups] == [
        (rc4_data["groups"]["alpha"], "Alpha"),
        (rc4_data["groups"]["beta"], "Beta"),
    ]


def test_rc4_filters_by_itinerary(db_session, rc4_data):
    report = report_service.rc4_tourist_experience(
        db_session, itinerary_id=rc4_data["itineraries"][0]
    )

    assert [row.visits for row in report.rows] == [2, 2, 2]
    assert report.summary.visits == 6
    assert report.summary.tourists == 2


def test_rc4_filters_by_group(db_session, rc4_data):
    report = report_service.rc4_tourist_experience(db_session, group_id=rc4_data["groups"]["beta"])

    assert [(row.id, row.visits) for row in report.rows] == [
        (rc4_data["activities"]["Canyon"], 1),
        (rc4_data["activities"]["Museum"], 1),
    ]
    assert report.summary.tourists == 1


def test_rc4_combines_both_filters(db_session, rc4_data):
    report = report_service.rc4_tourist_experience(
        db_session,
        itinerary_id=rc4_data["itineraries"][0],
        group_id=rc4_data["groups"]["beta"],
    )

    assert report.rows == []
    assert report.summary.visits == 0
    assert report.summary.tourists == 0


@pytest.mark.parametrize(
    ("sort", "order", "expected"),
    [
        (Rc4SortColumn.ACTIVITY_ID, SortOrder.DESC, ["Peak", "Museum", "Canyon"]),
        (Rc4SortColumn.ACTIVITY_NAME, SortOrder.DESC, ["Peak", "Museum", "Canyon"]),
        (Rc4SortColumn.EFFORT, SortOrder.DESC, ["Peak", "Museum", "Canyon"]),
        (Rc4SortColumn.VISITS, SortOrder.ASC, ["Peak", "Canyon", "Museum"]),
        (Rc4SortColumn.COMPLETED, SortOrder.DESC, ["Canyon", "Museum", "Peak"]),
        (Rc4SortColumn.RATING, SortOrder.ASC, ["Peak", "Museum", "Canyon"]),
        (Rc4SortColumn.SATISFACTION, SortOrder.DESC, ["Canyon", "Museum", "Peak"]),
        (Rc4SortColumn.ABANDONMENT, SortOrder.DESC, ["Museum", "Peak", "Canyon"]),
    ],
)
def test_rc4_sorts_by_any_column(db_session, rc4_data, sort, order, expected):
    by_name = {name: activity_id for name, activity_id in rc4_data["activities"].items()}

    report = report_service.rc4_tourist_experience(db_session, sort=sort, order=order)

    assert [row.id for row in report.rows] == [by_name[name] for name in expected]


def test_rc4_is_empty_without_visits(db_session, itinerary_owners):
    report = report_service.rc4_tourist_experience(db_session)

    assert report.rows == []
    assert [point.label for point in report.chart] == ["Bajo", "Medio", "Alto"]
    assert all(point.satisfaction == point.abandonment == 0 for point in report.chart)
    assert (report.summary.visits, report.summary.tourists, report.summary.rating) == (0, 0, None)
    assert report.itineraries == []
    assert report.groups == []


def test_rc4_sorts_rating_desc_with_nulls_last(db_session, rc4_data):
    from datetime import time

    from app.models.activity import Activity
    from app.models.itinerary_composition import ItineraryComposition
    from app.models.visit import Visit

    ref = db_session.get(Activity, rc4_data["activities"]["Peak"])
    unrated = Activity(
        name="Anchor",
        effort_level=1,
        duration=60,
        activity_type_code=ref.activity_type_code,
        category_id=ref.category_id,
        guide_id=ref.guide_id,
        attraction_id=ref.attraction_id,
    )
    db_session.add(unrated)
    db_session.flush()
    db_session.add(
        ItineraryComposition(
            itinerary_id=rc4_data["itineraries"][0],
            activity_id=unrated.id,
            order=10,
            day=1,
            start_time=time(12, 0),
        )
    )
    db_session.flush()
    db_session.add(
        Visit(
            itinerary_id=rc4_data["itineraries"][0],
            tourist_id=rc4_data["tourists"]["Ada"],
            assignment_date=rc4_data["assignment_date"],
            activity_id=unrated.id,
            status="skipped",
        )
    )
    db_session.commit()

    report = report_service.rc4_tourist_experience(
        db_session, sort=Rc4SortColumn.RATING, order=SortOrder.DESC
    )

    assert report.rows[-1].activity_name == "Anchor"
    assert report.rows[-1].rating is None
    assert all(row.rating is not None for row in report.rows[:-1])


def test_rc4_sorts_activity_name_case_insensitively(db_session, rc4_data):
    from datetime import time

    from app.models.activity import Activity
    from app.models.itinerary_composition import ItineraryComposition
    from app.models.visit import Visit

    ref = db_session.get(Activity, rc4_data["activities"]["Peak"])
    for index, name in enumerate(("albatross", "Bravo"), start=20):
        activity = Activity(
            name=name,
            effort_level=1,
            duration=60,
            activity_type_code=ref.activity_type_code,
            category_id=ref.category_id,
            guide_id=ref.guide_id,
            attraction_id=ref.attraction_id,
        )
        db_session.add(activity)
        db_session.flush()
        db_session.add(
            ItineraryComposition(
                itinerary_id=rc4_data["itineraries"][0],
                activity_id=activity.id,
                order=index,
                day=1,
                start_time=time(12, index),
            )
        )
        db_session.flush()
        db_session.add(
            Visit(
                itinerary_id=rc4_data["itineraries"][0],
                tourist_id=rc4_data["tourists"]["Ada"],
                assignment_date=rc4_data["assignment_date"],
                activity_id=activity.id,
                status="done",
                rating=3,
            )
        )
    db_session.commit()

    report = report_service.rc4_tourist_experience(
        db_session, sort=Rc4SortColumn.ACTIVITY_NAME, order=SortOrder.ASC
    )

    names = [row.activity_name for row in report.rows]
    assert names.index("albatross") < names.index("Bravo")


def test_rc4_sorts_group_options_case_insensitively(db_session, rc4_data, itinerary_owners):
    from app.models.assignment import Assignment
    from app.models.membership import Membership
    from app.models.travel_group import TravelGroup
    from app.models.visit import Visit
    from app.schemas.user import TouristCreate

    admin_id = package_service.get_package(db_session, itinerary_owners["package_id"]).admin_id
    guide_id = itinerary_owners["guide_id"]
    group = TravelGroup(name="aardvark", guide_id=guide_id)
    db_session.add(group)
    db_session.flush()
    tourist = user_service.create_user(
        db_session,
        TouristCreate(
            name="Zoe",
            role="tourist",
            email="zoe-rc4@example.com",
            password="x",
            age=29,
        ),
    )
    db_session.add(Membership(tourist_id=tourist.id, travel_group_id=group.id))
    db_session.add(
        Assignment(
            itinerary_id=rc4_data["itineraries"][0],
            tourist_id=tourist.id,
            assignment_date=rc4_data["assignment_date"],
            admin_id=admin_id,
        )
    )
    db_session.add(
        Visit(
            itinerary_id=rc4_data["itineraries"][0],
            tourist_id=tourist.id,
            assignment_date=rc4_data["assignment_date"],
            activity_id=rc4_data["activities"]["Canyon"],
            status="done",
            rating=4,
        )
    )
    db_session.commit()

    report = report_service.rc4_tourist_experience(db_session)

    names = [group.name for group in report.groups]
    assert names.index("aardvark") < names.index("Alpha")


def test_rc4_group_options_query_is_valid_for_postgresql():
    """DISTINCT with an ORDER BY expression outside the select list fails on PostgreSQL."""
    from sqlalchemy.dialects import postgresql

    sql = str(report_service._rc4_group_options_statement().compile(dialect=postgresql.dialect()))

    assert "GROUP BY" in sql
    assert "DISTINCT" not in sql
    assert "ORDER BY lower(" in sql


def test_rc5_compares_each_itinerary_with_its_parametrization(db_session, rc5_data):
    report = report_service.rc5_compare_packages(db_session)
    by_id = {row.id: row for row in report.rows}
    ids = rc5_data["itineraries"]

    first = by_id[ids["first"]]
    assert (first.package_id, first.status, first.assigned) == (
        rc5_data["packages"]["andes"],
        ItineraryStatus.APPROVED,
        False,
    )
    assert first.creation_date == date(2026, 1, 10)
    assert first.activity_count == 3
    assert [(item.activity_type_code, item.count) for item in first.activity_types] == [
        ("visita", 1),
        ("excursion", 1),
        ("taller", 1),
    ]
    assert first.proportion == [33, 33, 34]
    assert (first.covered_categories, first.package_categories, first.high_effort) == (2, 2, 1)
    assert (first.criteria_met, first.criteria_total, first.balanced) == (4, 4, True)

    second = by_id[ids["second"]]
    assert second.proportion == [50, 50, 0]
    assert (second.covered_categories, second.package_categories) == (1, 1)
    assert (second.criteria_met, second.criteria_total, second.balanced) == (2, 4, False)

    third = by_id[ids["third"]]
    assert third.assigned is True
    assert third.proportion == [100, 0, 0]
    assert (third.covered_categories, third.package_categories, third.high_effort) == (1, 2, 0)
    assert (third.criteria_met, third.criteria_total, third.balanced) == (3, 4, False)


def test_rc5_charts_aggregate_activities_by_package(db_session, rc5_data):
    report = report_service.rc5_compare_packages(db_session)

    assert [
        (point.package_name, point.visita, point.excursion, point.taller)
        for point in report.type_chart
    ] == [
        ("Alps", 1, 1, 0),
        ("Andes", 2, 1, 1),
    ]
    assert [
        (point.package_name, point.low, point.medium, point.high) for point in report.effort_chart
    ] == [
        ("Alps", 1, 0, 1),
        ("Andes", 2, 1, 1),
    ]


def test_rc5_summary_counts_itineraries_activities_and_balance(db_session, rc5_data):
    summary = report_service.rc5_compare_packages(db_session).summary

    assert summary.itineraries == 3
    assert summary.packages == 2
    assert summary.activities == 6
    assert (summary.balanced, summary.unbalanced, summary.high_effort) == (1, 2, 2)


@pytest.mark.parametrize(
    ("subset", "expected"),
    [
        (Rc5Set.ALL, ["second", "first", "third"]),
        (Rc5Set.APPROVED, ["first"]),
        (Rc5Set.PENDING, ["second"]),
        (Rc5Set.VALIDATED, ["third"]),
        (Rc5Set.REJECTED, []),
        (Rc5Set.ASSIGNED, ["third"]),
    ],
)
def test_rc5_filters_by_subset(db_session, rc5_data, subset, expected):
    ids = rc5_data["itineraries"]

    report = report_service.rc5_compare_packages(db_session, itinerary_set=subset)

    assert [row.id for row in report.rows] == [ids[name] for name in expected]


def test_rc5_filters_by_date_range(db_session, rc5_data):
    ids = rc5_data["itineraries"]
    from_date = report_service.rc5_compare_packages(db_session, date_from=date(2026, 2, 1))
    to_date = report_service.rc5_compare_packages(db_session, date_to=date(2026, 2, 28))
    both = report_service.rc5_compare_packages(
        db_session, date_from=date(2026, 2, 1), date_to=date(2026, 2, 28)
    )

    assert [row.id for row in from_date.rows] == [ids["second"], ids["third"]]
    assert [row.id for row in to_date.rows] == [ids["second"], ids["first"]]
    assert [row.id for row in both.rows] == [ids["second"]]


@pytest.mark.parametrize(
    ("sort", "order", "expected"),
    [
        (Rc5SortColumn.ID, SortOrder.ASC, ["first", "second", "third"]),
        (Rc5SortColumn.PACKAGE, SortOrder.DESC, ["first", "third", "second"]),
        (Rc5SortColumn.CREATION_DATE, SortOrder.DESC, ["third", "second", "first"]),
        (Rc5SortColumn.STATUS, SortOrder.ASC, ["first", "second", "third"]),
        (Rc5SortColumn.ASSIGNED, SortOrder.DESC, ["third", "second", "first"]),
        (Rc5SortColumn.ACTIVITY_COUNT, SortOrder.DESC, ["first", "second", "third"]),
        (Rc5SortColumn.PROPORTION, SortOrder.ASC, ["first", "second", "third"]),
        (Rc5SortColumn.COVERAGE, SortOrder.ASC, ["third", "second", "first"]),
        (Rc5SortColumn.PACKAGE_CATEGORIES, SortOrder.DESC, ["first", "third", "second"]),
        (Rc5SortColumn.HIGH_EFFORT, SortOrder.DESC, ["second", "first", "third"]),
        (Rc5SortColumn.CRITERIA_MET, SortOrder.DESC, ["first", "third", "second"]),
        (Rc5SortColumn.BALANCED, SortOrder.ASC, ["second", "third", "first"]),
    ],
)
def test_rc5_sorts_by_any_column(db_session, rc5_data, sort, order, expected):
    ids = rc5_data["itineraries"]

    report = report_service.rc5_compare_packages(db_session, sort=sort, order=order)

    assert [row.id for row in report.rows] == [ids[name] for name in expected]


def test_rc5_is_empty_without_itineraries(db_session, itinerary_owners):
    report = report_service.rc5_compare_packages(db_session)

    assert report.rows == []
    assert report.type_chart == []
    assert report.effort_chart == []
    assert report.summary.itineraries == 0


def test_rc5_percentages_sum_to_100_when_rounding_overflows():
    percentages = report_service._rc5_percentages(
        Counter({"visita": 3, "excursion": 5, "taller": 0})
    )

    assert percentages == [38, 62, 0]
    assert sum(percentages) == 100


def test_rc5_sorts_by_package_case_insensitively(db_session, itinerary_owners):
    admin_id = package_service.get_package(db_session, itinerary_owners["package_id"]).admin_id
    zapato_id = package_service.create_package(
        db_session, PackageCreate(name="Zapato", destination="X", admin_id=admin_id)
    ).id
    alps_id = package_service.create_package(
        db_session, PackageCreate(name="alps", destination="Y", admin_id=admin_id)
    ).id
    for package_id in (zapato_id, alps_id):
        itinerary_service.create_itinerary(
            db_session,
            ItineraryCreate(
                creation_date=date(2026, 1, 1),
                activity_count=1,
                package_id=package_id,
                guide_id=itinerary_owners["guide_id"],
            ),
        )

    report = report_service.rc5_compare_packages(db_session)

    assert [row.package_name for row in report.rows] == ["alps", "Zapato"]


@pytest.fixture
def rc6_data(db_session, itinerary_owners, insert_activity):
    """Two packages, four tourists, three groups and visits with mixed outcomes."""
    andes_id, gil_id = itinerary_owners["package_id"], itinerary_owners["guide_id"]
    admin_id = package_service.get_package(db_session, andes_id).admin_id
    alps_id = package_service.create_package(
        db_session, PackageCreate(name="Alps", destination="Swiss", admin_id=admin_id)
    ).id
    ana_id = user_service.create_user(
        db_session,
        GuideCreate(
            name="Ana", role="guide", email="ana@example.com", password="x", specialty="Nature"
        ),
    ).id
    tourists = [
        user_service.create_user(
            db_session,
            TouristCreate(
                name=name,
                role="tourist",
                email=f"{name.lower()}@example.com",
                password="x",
                age=30,
            ),
        )
        for name in ("Ada", "Bob", "Eve", "Dan")
    ]
    ada, bob, eve, dan = tourists

    andes_itinerary = itinerary_service.create_itinerary(
        db_session,
        ItineraryCreate(
            creation_date=date(2026, 1, 1), activity_count=3, package_id=andes_id, guide_id=gil_id
        ),
    )
    alps_itinerary = itinerary_service.create_itinerary(
        db_session,
        ItineraryCreate(
            creation_date=date(2026, 1, 2), activity_count=1, package_id=alps_id, guide_id=ana_id
        ),
    )

    activities = []
    for name, effort, guide_id in (
        ("Low", 1, gil_id),
        ("Mid", 2, ana_id),
        ("High", 3, gil_id),
        ("Low Alps", 1, ana_id),
    ):
        activity = insert_activity(name)
        activity.effort_level = effort
        activity.guide_id = guide_id
        activities.append(activity)
    low, mid, high, low_alps = activities
    db_session.commit()

    for order, activity in enumerate((low, mid, high), start=1):
        db_session.add(
            ItineraryComposition(
                itinerary_id=andes_itinerary.id,
                activity_id=activity.id,
                order=order,
                day=1,
                start_time=time(8 + order),
            )
        )
    db_session.add(
        ItineraryComposition(
            itinerary_id=alps_itinerary.id,
            activity_id=low_alps.id,
            order=1,
            day=1,
            start_time=time(9),
        )
    )

    andes_date, alps_date = date(2026, 3, 1), date(2026, 3, 2)
    for tourist in tourists:
        db_session.add(
            Assignment(
                itinerary_id=andes_itinerary.id,
                tourist_id=tourist.id,
                assignment_date=andes_date,
                admin_id=admin_id,
            )
        )
    db_session.add(
        Assignment(
            itinerary_id=alps_itinerary.id,
            tourist_id=ada.id,
            assignment_date=alps_date,
            admin_id=admin_id,
        )
    )

    def visit(tourist_id, itinerary_id, activity_id, visit_date, status, rating=None):
        db_session.add(
            Visit(
                itinerary_id=itinerary_id,
                tourist_id=tourist_id,
                assignment_date=visit_date,
                activity_id=activity_id,
                status=status,
                rating=rating,
            )
        )

    for tourist_id, ratings in (
        (ada.id, (5, 3, None)),
        (bob.id, (4, None, 2)),
        (eve.id, (None, 2, 1)),
        (dan.id, (5, 5, 5)),
    ):
        for activity, rating in zip((low, mid, high), ratings):
            if rating is None:
                visit(tourist_id, andes_itinerary.id, activity.id, andes_date, "skipped")
            else:
                visit(tourist_id, andes_itinerary.id, activity.id, andes_date, "done", rating)
    visit(ada.id, alps_itinerary.id, low_alps.id, alps_date, "done", 1)

    groups = [
        TravelGroup(name="Andes Group", guide_id=gil_id),
        TravelGroup(name="Mixed Group", guide_id=ana_id),
        TravelGroup(name="Only Eve", guide_id=gil_id),
    ]
    db_session.add_all(groups)
    db_session.flush()
    for tourist in (ada, bob, eve):
        db_session.add(Membership(tourist_id=tourist.id, travel_group_id=groups[0].id))
    for tourist in (bob, dan):
        db_session.add(Membership(tourist_id=tourist.id, travel_group_id=groups[1].id))
    db_session.add(Membership(tourist_id=eve.id, travel_group_id=groups[2].id))

    def request(tourist_id, itinerary_id, assignment_date, request_date):
        db_session.add(
            ModificationRequest(
                itinerary_id=itinerary_id,
                tourist_id=tourist_id,
                assignment_date=assignment_date,
                guide_id=gil_id,
                request_date=request_date,
                description="Change the route",
            )
        )

    request(ada.id, andes_itinerary.id, andes_date, datetime(2026, 3, 3, 10))
    request(bob.id, andes_itinerary.id, andes_date, datetime(2026, 3, 4, 10))
    request(ada.id, alps_itinerary.id, alps_date, datetime(2026, 3, 5, 10))
    db_session.commit()
    return {
        "andes_id": andes_id,
        "alps_id": alps_id,
        "andes_itinerary_id": andes_itinerary.id,
        "alps_itinerary_id": alps_itinerary.id,
        "andes_date": andes_date,
        "alps_date": alps_date,
        "ada_id": ada.id,
        "bob_id": bob.id,
        "activity_ids": [activity.id for activity in activities],
        "group_ids": [group.id for group in groups],
    }


def test_rc6_scatter_correlates_effort_with_mean_rating(db_session, rc6_data):
    report = report_service.rc6_effort_and_rating(db_session)

    assert [
        (point.package_name, point.effort.value, point.effort_value, point.visits, point.rated)
        for point in report.scatter
    ] == [
        ("Alps", "low", 1, 1, 1),
        ("Andes", "low", 1, 4, 3),
        ("Andes", "medium", 2, 4, 3),
        ("Andes", "high", 3, 4, 3),
    ]
    assert [round(point.rating, 2) for point in report.scatter] == [1.0, 4.67, 3.33, 2.67]
    assert report.trend is not None
    assert report.trend.slope < 0
    assert report.trend.correlation is not None and -1 <= report.trend.correlation <= 1
    assert report.trend.from_[0] == 1 and report.trend.to[0] == 3

    andes = report_service.rc6_effort_and_rating(db_session, package_id=rc6_data["andes_id"])
    assert andes.trend is not None and andes.trend.correlation < -0.9


def test_rc6_package_chart_and_effort_summary(db_session, rc6_data):
    report = report_service.rc6_effort_and_rating(db_session)

    chart = [
        (point.package_name, point.low, point.medium, point.high) for point in report.package_chart
    ]
    assert chart == [
        ("Alps", 1.0, None, None),
        ("Andes", 14 / 3, 10 / 3, 8 / 3),
    ]
    summary = [
        (item.label, item.visits, item.rated, item.abandonment) for item in report.effort_summary
    ]
    assert summary == [
        ("Bajo", 5, 4, 20.0),
        ("Medio", 4, 3, 25.0),
        ("Alto", 4, 3, 25.0),
    ]
    assert round(report.effort_summary[0].rating, 2) == 3.75


def test_rc6_ranks_abandonment_with_its_creator_and_package(db_session, rc6_data):
    report = report_service.rc6_effort_and_rating(db_session)

    assert [
        (row.activity_name, row.guide_name, row.package_name, row.visits, row.skipped)
        for row in report.abandonment
    ] == [
        ("Mid", "Ana", "Andes", 4, 1),
        ("Low", "Gil", "Andes", 4, 1),
        ("High", "Gil", "Andes", 4, 1),
        ("Low Alps", "Ana", "Alps", 1, 0),
    ]
    assert [row.abandonment for row in report.abandonment] == [25.0, 25.0, 25.0, 0.0]
    assert report.abandonment[0].activity_id == rc6_data["activity_ids"][1]
    assert report.abandonment[0].id == f"{rc6_data['activity_ids'][1]}-{rc6_data['andes_id']}"


def test_rc6_sorts_abandonment_by_any_column(db_session, rc6_data):
    expected = {
        (Rc6AbandonmentSortColumn.ACTIVITY_NAME, SortOrder.ASC): [
            "High",
            "Low",
            "Low Alps",
            "Mid",
        ],
        (Rc6AbandonmentSortColumn.GUIDE, SortOrder.ASC): ["Low Alps", "Mid", "High", "Low"],
        (Rc6AbandonmentSortColumn.PACKAGE, SortOrder.ASC): ["Low Alps", "High", "Low", "Mid"],
        (Rc6AbandonmentSortColumn.EFFORT, SortOrder.ASC): ["Low", "Low Alps", "Mid", "High"],
        (Rc6AbandonmentSortColumn.EFFORT, SortOrder.DESC): ["High", "Mid", "Low Alps", "Low"],
        (Rc6AbandonmentSortColumn.VISITS, SortOrder.ASC): ["Low Alps", "High", "Low", "Mid"],
        (Rc6AbandonmentSortColumn.SKIPPED, SortOrder.ASC): ["Low Alps", "High", "Low", "Mid"],
        (Rc6AbandonmentSortColumn.ABANDONMENT, SortOrder.ASC): [
            "Low Alps",
            "High",
            "Low",
            "Mid",
        ],
        (Rc6AbandonmentSortColumn.ABANDONMENT, SortOrder.DESC): [
            "Mid",
            "Low",
            "High",
            "Low Alps",
        ],
    }

    for (sort, order), names in expected.items():
        report = report_service.rc6_effort_and_rating(
            db_session, abandonment_sort=sort, abandonment_order=order
        )

        assert [row.activity_name for row in report.abandonment] == names


def test_rc6_compares_each_requester_with_each_of_their_groups(db_session, rc6_data):
    report = report_service.rc6_effort_and_rating(db_session)

    rows = {(row.tourist_name, row.group_name, row.package_name): row for row in report.requesters}
    assert set(rows) == {
        ("Ada", "Andes Group", "Alps"),
        ("Ada", "Andes Group", "Andes"),
        ("Bob", "Andes Group", "Andes"),
        ("Bob", "Mixed Group", "Andes"),
    }
    ada = rows[("Ada", "Andes Group", "Andes")]
    assert (ada.requests, ada.visits, ada.rated, ada.rating) == (1, 3, 2, 4.0)
    assert (ada.group_rating, ada.difference) == (2.25, 1.75)
    bob = rows[("Bob", "Andes Group", "Andes")]
    assert round(bob.group_rating, 2) == 2.75 and round(bob.difference, 2) == 0.25
    mixed = rows[("Bob", "Mixed Group", "Andes")]
    assert mixed.group_rating == 5.0 and mixed.difference == -2.0
    # Only Eve belongs to the third group, so there is no other member to compare with
    alps = rows[("Ada", "Andes Group", "Alps")]
    assert alps.rating == 1.0 and alps.group_rating is None and alps.difference is None


def test_rc6_sorts_requesters_by_any_column(db_session, rc6_data):
    default = report_service.rc6_effort_and_rating(db_session).requesters
    assert [(row.tourist_name, row.package_name) for row in default] == [
        ("Ada", "Alps"),
        ("Ada", "Andes"),
        ("Bob", "Andes"),
        ("Bob", "Andes"),
    ]

    expected = {
        (Rc6RequesterSortColumn.TOURIST, SortOrder.DESC): [
            ("Bob", "Mixed Group", "Andes"),
            ("Bob", "Andes Group", "Andes"),
            ("Ada", "Andes Group", "Andes"),
            ("Ada", "Andes Group", "Alps"),
        ],
        (Rc6RequesterSortColumn.GROUP, SortOrder.ASC): [
            ("Ada", "Andes Group", "Alps"),
            ("Ada", "Andes Group", "Andes"),
            ("Bob", "Andes Group", "Andes"),
            ("Bob", "Mixed Group", "Andes"),
        ],
        (Rc6RequesterSortColumn.GROUP, SortOrder.DESC): [
            ("Bob", "Mixed Group", "Andes"),
            ("Bob", "Andes Group", "Andes"),
            ("Ada", "Andes Group", "Andes"),
            ("Ada", "Andes Group", "Alps"),
        ],
        (Rc6RequesterSortColumn.PACKAGE, SortOrder.ASC): [
            ("Ada", "Andes Group", "Alps"),
            ("Ada", "Andes Group", "Andes"),
            ("Bob", "Andes Group", "Andes"),
            ("Bob", "Mixed Group", "Andes"),
        ],
        (Rc6RequesterSortColumn.PACKAGE, SortOrder.DESC): [
            ("Bob", "Mixed Group", "Andes"),
            ("Bob", "Andes Group", "Andes"),
            ("Ada", "Andes Group", "Andes"),
            ("Ada", "Andes Group", "Alps"),
        ],
        (Rc6RequesterSortColumn.RATING, SortOrder.ASC): [
            ("Ada", "Andes Group", "Alps"),
            ("Bob", "Andes Group", "Andes"),
            ("Bob", "Mixed Group", "Andes"),
            ("Ada", "Andes Group", "Andes"),
        ],
        (Rc6RequesterSortColumn.RATING, SortOrder.DESC): [
            ("Ada", "Andes Group", "Andes"),
            ("Bob", "Mixed Group", "Andes"),
            ("Bob", "Andes Group", "Andes"),
            ("Ada", "Andes Group", "Alps"),
        ],
        (Rc6RequesterSortColumn.GROUP_RATING, SortOrder.ASC): [
            ("Ada", "Andes Group", "Alps"),
            ("Ada", "Andes Group", "Andes"),
            ("Bob", "Andes Group", "Andes"),
            ("Bob", "Mixed Group", "Andes"),
        ],
        (Rc6RequesterSortColumn.GROUP_RATING, SortOrder.DESC): [
            ("Bob", "Mixed Group", "Andes"),
            ("Bob", "Andes Group", "Andes"),
            ("Ada", "Andes Group", "Andes"),
            ("Ada", "Andes Group", "Alps"),
        ],
        (Rc6RequesterSortColumn.DIFFERENCE, SortOrder.ASC): [
            ("Ada", "Andes Group", "Alps"),
            ("Bob", "Mixed Group", "Andes"),
            ("Bob", "Andes Group", "Andes"),
            ("Ada", "Andes Group", "Andes"),
        ],
        (Rc6RequesterSortColumn.DIFFERENCE, SortOrder.DESC): [
            ("Ada", "Andes Group", "Andes"),
            ("Bob", "Andes Group", "Andes"),
            ("Bob", "Mixed Group", "Andes"),
            ("Ada", "Andes Group", "Alps"),
        ],
    }

    for (sort, order), rows in expected.items():
        report = report_service.rc6_effort_and_rating(
            db_session, requesters_sort=sort, requesters_order=order
        )

        assert [
            (row.tourist_name, row.group_name, row.package_name) for row in report.requesters
        ] == rows


def test_rc6_summary_counts_visits_requests_and_tourists(db_session, rc6_data):
    report = report_service.rc6_effort_and_rating(db_session)

    assert report.summary.packages == 2
    assert report.summary.activities == 4
    assert (report.summary.visits, report.summary.completed, report.summary.skipped) == (13, 10, 3)
    assert (report.summary.rated, report.summary.rating) == (10, pytest.approx(3.3))
    assert report.summary.abandonment == pytest.approx(3 * 100 / 13)
    assert (report.summary.requesters, report.summary.requests) == (2, 3)


def test_rc6_summary_counts_requesters_without_a_travel_group(
    db_session, rc6_data, itinerary_owners
):
    admin_id = package_service.get_package(db_session, itinerary_owners["package_id"]).admin_id
    cara = user_service.create_user(
        db_session,
        TouristCreate(name="Cara", role="tourist", email="cara@example.com", password="x", age=30),
    )
    db_session.add(
        Assignment(
            itinerary_id=rc6_data["andes_itinerary_id"],
            tourist_id=cara.id,
            assignment_date=rc6_data["andes_date"],
            admin_id=admin_id,
        )
    )
    db_session.add(
        ModificationRequest(
            itinerary_id=rc6_data["andes_itinerary_id"],
            tourist_id=cara.id,
            assignment_date=rc6_data["andes_date"],
            guide_id=itinerary_owners["guide_id"],
            request_date=datetime(2026, 3, 6, 10),
            description="No group",
        )
    )
    db_session.commit()

    report = report_service.rc6_effort_and_rating(db_session)

    assert report.summary.requesters == 3
    assert report.summary.requests == 4
    assert "Cara" not in {row.tourist_name for row in report.requesters}


def test_rc6_filters_by_package(db_session, rc6_data):
    report = report_service.rc6_effort_and_rating(db_session, package_id=rc6_data["alps_id"])

    assert [point.package_name for point in report.scatter] == ["Alps"]
    assert [row.activity_name for row in report.abandonment] == ["Low Alps"]
    assert [(row.tourist_name, row.package_name) for row in report.requesters] == [("Ada", "Alps")]
    assert report.summary.visits == 1 and report.summary.requests == 1


def test_rc6_filters_visits_and_requests_by_date(db_session, rc6_data):
    report = report_service.rc6_effort_and_rating(db_session, date_to=date(2026, 3, 3))

    assert report.summary.visits == 13 and report.summary.requests == 1
    assert [(row.tourist_name, row.package_name) for row in report.requesters] == [("Ada", "Andes")]

    late = report_service.rc6_effort_and_rating(db_session, date_from=date(2026, 3, 4))
    assert late.summary.visits == 0
    assert [row.tourist_name for row in late.requesters] == ["Ada", "Bob", "Bob"]
    assert all(row.rating is None and row.group_rating is None for row in late.requesters)


def test_rc6_abandonment_is_limited_to_ten_activities(db_session, rc6_data, insert_activity):
    for index in range(8):
        activity = insert_activity(f"Extra {index}")
        db_session.add(
            ItineraryComposition(
                itinerary_id=rc6_data["andes_itinerary_id"],
                activity_id=activity.id,
                order=10 + index,
                day=2,
                start_time=time(9),
            )
        )
        db_session.add(
            Visit(
                itinerary_id=rc6_data["andes_itinerary_id"],
                tourist_id=rc6_data["ada_id"],
                assignment_date=rc6_data["andes_date"],
                activity_id=activity.id,
                status="skipped",
            )
        )
    db_session.commit()

    rows = report_service.rc6_effort_and_rating(db_session).abandonment

    assert len(rows) == 10
    assert [row.abandonment for row in rows] == [100.0] * 8 + [25.0, 25.0]
    assert {row.activity_name for row in rows[:8]} == {f"Extra {index}" for index in range(8)}
    assert {row.activity_name for row in rows[8:]} == {"High", "Low"}


def test_rc6_is_empty_without_visits_or_requests(db_session):
    report = report_service.rc6_effort_and_rating(db_session)

    assert report.scatter == [] and report.package_chart == [] and report.abandonment == []
    assert report.requesters == [] and report.trend is None
    assert report.summary.visits == 0 and report.summary.rating is None


def test_rc6_splits_a_shared_activity_by_package(db_session, rc6_data, insert_activity):
    shared = insert_activity("Shared")
    for itinerary_id, visit_date, start_time in (
        (rc6_data["andes_itinerary_id"], rc6_data["andes_date"], time(12)),
        (rc6_data["alps_itinerary_id"], rc6_data["alps_date"], time(10)),
    ):
        db_session.add(
            ItineraryComposition(
                itinerary_id=itinerary_id,
                activity_id=shared.id,
                order=20,
                day=2,
                start_time=start_time,
            )
        )
        db_session.add(
            Visit(
                itinerary_id=itinerary_id,
                tourist_id=rc6_data["ada_id"],
                assignment_date=visit_date,
                activity_id=shared.id,
                status="skipped",
            )
        )
    db_session.commit()

    report = report_service.rc6_effort_and_rating(db_session)
    rows = [row for row in report.abandonment if row.activity_id == shared.id]

    assert len(rows) == 2
    assert {row.package_id for row in rows} == {rc6_data["andes_id"], rc6_data["alps_id"]}
    assert {row.id for row in rows} == {
        f"{shared.id}-{rc6_data['andes_id']}",
        f"{shared.id}-{rc6_data['alps_id']}",
    }
    assert all(row.abandonment == 100.0 for row in rows)


def test_rc6_trend_is_none_without_effort_variance():
    points = [
        Rc6ScatterPoint(
            package_id=1,
            package_name="Andes",
            effort=EffortLevel.LOW,
            effort_value=1,
            rating=4,
            visits=1,
            rated=1,
        ),
        Rc6ScatterPoint(
            package_id=2,
            package_name="Alps",
            effort=EffortLevel.LOW,
            effort_value=1,
            rating=2,
            visits=1,
            rated=1,
        ),
    ]

    assert report_service._rc6_trend(points) is None


def test_rc6_trend_has_no_correlation_without_rating_variance():
    points = [
        Rc6ScatterPoint(
            package_id=1,
            package_name="Andes",
            effort=EffortLevel.LOW,
            effort_value=1,
            rating=3,
            visits=1,
            rated=1,
        ),
        Rc6ScatterPoint(
            package_id=2,
            package_name="Alps",
            effort=EffortLevel.HIGH,
            effort_value=3,
            rating=3,
            visits=1,
            rated=1,
        ),
    ]

    trend = report_service._rc6_trend(points)

    assert trend is not None
    assert (trend.slope, trend.intercept, trend.correlation) == (0, 3, None)
    assert trend.from_ == (1, 3) and trend.to == (3, 3)


def test_rc3_returns_guide_validations_and_manager_approvals(db_session, rc3_data):
    report = report_service.rc3_reviewed_itineraries(db_session)

    first, second, third = rc3_data["itineraries"]
    assert [
        (row.itinerary_id, row.package_name, row.reviewer_name, row.review_date, row.result)
        for row in report.rows
    ] == [
        (third, "Alps", "Marta", date(2026, 3, 5), ItineraryStatus.REJECTED),
        (first, "Andes", "Marta", date(2026, 2, 20), ItineraryStatus.APPROVED),
        (second, "Andes", "Rosa", date(2026, 2, 10), ItineraryStatus.REJECTED),
        (first, "Andes", "Rosa", date(2026, 1, 15), ItineraryStatus.VALIDATED),
    ]
    assert all(row.guide_name == "Gil" for row in report.rows)
    assert [row.observations for row in report.rows] == [
        "Too long",
        "Looks good",
        "Fix the pace",
        None,
    ]
    assert report.rows[0].key == f"{third}-{rc3_data['manager_id']}-2026-03-05-rejected"


def test_rc3_filters_by_reviewer(db_session, rc3_data):
    report = report_service.rc3_reviewed_itineraries(
        db_session, reviewer_id=rc3_data["reviewer_id"]
    )

    assert [(row.reviewer_name, row.result) for row in report.rows] == [
        ("Rosa", ItineraryStatus.REJECTED),
        ("Rosa", ItineraryStatus.VALIDATED),
    ]
    assert report.summary.model_dump() == {
        "validations": 2,
        "approved": 0,
        "returned": 1,
        "itineraries": 2,
    }


def test_rc3_filters_by_review_date_range(db_session, rc3_data):
    report = report_service.rc3_reviewed_itineraries(
        db_session, date_from=date(2026, 2, 1), date_to=date(2026, 2, 28)
    )

    assert [(row.reviewer_name, row.review_date) for row in report.rows] == [
        ("Marta", date(2026, 2, 20)),
        ("Rosa", date(2026, 2, 10)),
    ]


@pytest.mark.parametrize(
    ("sort", "order", "expected"),
    [
        (Rc3SortColumn.PACKAGE, SortOrder.ASC, ["Alps", "Andes", "Andes", "Andes"]),
        (Rc3SortColumn.REVIEWER, SortOrder.ASC, ["Marta", "Marta", "Rosa", "Rosa"]),
        (
            Rc3SortColumn.RESULT,
            SortOrder.ASC,
            [
                ItineraryStatus.APPROVED,
                ItineraryStatus.REJECTED,
                ItineraryStatus.REJECTED,
                ItineraryStatus.VALIDATED,
            ],
        ),
    ],
)
def test_rc3_sorts_by_the_requested_column(db_session, rc3_data, sort, order, expected):
    report = report_service.rc3_reviewed_itineraries(db_session, sort=sort, order=order)

    values = [getattr(row, sort.value) for row in report.rows]
    assert values == expected


def test_rc3_chart_counts_reviews_by_month_and_result(db_session, rc3_data):
    report = report_service.rc3_reviewed_itineraries(db_session)

    assert [
        (point.month, point.label, point.approved, point.returned, point.validated)
        for point in report.chart
    ] == [
        ("2026-01", "ene 2026", 0, 0, 1),
        ("2026-02", "feb 2026", 1, 1, 0),
        ("2026-03", "mar 2026", 0, 1, 0),
    ]


def test_rc3_summarizes_reviews_and_distinct_itineraries(db_session, rc3_data):
    summary = report_service.rc3_reviewed_itineraries(db_session).summary

    assert summary.model_dump() == {
        "validations": 4,
        "approved": 1,
        "returned": 2,
        "itineraries": 3,
    }


def test_rc3_returns_reviewer_options(db_session, rc3_data):
    report = report_service.rc3_reviewed_itineraries(db_session)

    assert [(reviewer.id, reviewer.name) for reviewer in report.reviewers] == [
        (rc3_data["manager_id"], "Marta"),
        (rc3_data["reviewer_id"], "Rosa"),
    ]


def test_rc3_is_empty_without_reviews(db_session):
    report = report_service.rc3_reviewed_itineraries(db_session)

    assert report.rows == []
    assert report.chart == []
    assert report.reviewers == []
    assert report.summary.model_dump() == {
        "validations": 0,
        "approved": 0,
        "returned": 0,
        "itineraries": 0,
    }
