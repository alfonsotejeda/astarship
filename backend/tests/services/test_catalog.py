"""Tests for the tourist-facing catalogue service (RN-09)."""

from datetime import date, time

import pytest

from app.schemas.catalog import CatalogPackageDetail
from app.services import catalog as catalog_service


def test_list_only_offers_approved_packages_with_approved_itineraries(db_session, catalog_data):
    packages = catalog_service.list_catalog_packages(db_session)

    assert [package.id for package in packages] == [catalog_data["package_id"]]
    assert [package.name for package in packages] == ["Andes"]


def test_list_reports_categories_days_attractions_and_rating(db_session, catalog_data):
    packages = catalog_service.list_catalog_packages(db_session)
    package = packages[0]

    assert {category.name for category in package.categories} == {"Nature", "Culture"}
    assert package.itinerary_count == 2
    assert (package.min_days, package.max_days) == (1, 2)
    assert package.attraction_count == 2
    # The two trips are rated 4 and 2, so the package rating is their mean.
    assert package.rating == 3.0


def test_get_returns_approved_itineraries_with_ordered_stops(db_session, catalog_data):
    package = catalog_service.get_catalog_package(db_session, catalog_data["package_id"])

    assert package is not None
    assert isinstance(package, CatalogPackageDetail)
    assert [itinerary.id for itinerary in package.itineraries] == [
        catalog_data["offered_itinerary_id"],
        catalog_data["second_itinerary_id"],
    ]
    assert [day.day for day in package.itineraries[0].days] == [1, 2]
    first_day = package.itineraries[0].days[0]
    assert first_day.date == date(2026, 10, 1)
    assert [(stop.order, stop.start_time, stop.activity_name) for stop in first_day.stops] == [
        (1, time(9), "City walk"),
        (2, time(11), "Museum visit"),
    ]
    assert package.itineraries[0].days[1].date == date(2026, 10, 2)
    assert package.itineraries[0].activity_count == 3
    assert {attraction.name for attraction in package.attractions} == {"Sierra", "Museum"}


def test_get_includes_effort_counts_and_trip_ratings(db_session, catalog_data):
    package = catalog_service.get_catalog_package(db_session, catalog_data["package_id"])

    assert package is not None
    itinerary = package.itineraries[0]
    assert itinerary.effort.model_dump() == {"low": 1, "medium": 1, "high": 1}
    # The two trips are rated 4 and 2, so the itinerary rating is their mean.
    assert itinerary.rating == 3.0
    assert package.rating == 3.0


def test_get_excludes_unapproved_itineraries(db_session, catalog_data):
    package = catalog_service.get_catalog_package(db_session, catalog_data["package_id"])

    assert package is not None
    assert catalog_data["pending_itinerary_id"] not in [
        itinerary.id for itinerary in package.itineraries
    ]
    assert all(
        day.date != date(2026, 10, 6)
        for itinerary in package.itineraries
        for day in itinerary.days
    )


@pytest.mark.parametrize("key", ["validated_package_id", "empty_package_id"])
def test_get_hides_packages_that_are_not_offered(db_session, catalog_data, key):
    assert catalog_service.get_catalog_package(db_session, catalog_data[key]) is None


def test_get_returns_none_for_unknown_package(db_session, catalog_data):
    assert catalog_service.get_catalog_package(db_session, 999) is None
