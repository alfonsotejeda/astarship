"""Tests for the tourist-facing catalogue routes (RN-09)."""

import pytest

LIST_URL = "/api/catalog/packages"


def test_list_returns_offered_packages(client, catalog_data):
    response = client.get(LIST_URL)

    assert response.status_code == 200
    body = response.json()
    assert [package["id"] for package in body] == [catalog_data["package_id"]]
    package = body[0]
    assert package == {
        "id": catalog_data["package_id"],
        "name": "Andes",
        "destination": "Peru",
        "categories": [
            {"id": catalog_data["category_ids"]["culture"], "name": "Culture"},
            {"id": catalog_data["category_ids"]["nature"], "name": "Nature"},
        ],
        "itinerary_count": 2,
        "min_days": 1,
        "max_days": 2,
        "attraction_count": 2,
        "rating": 3.0,
    }


def test_list_requires_authentication(anonymous_client, catalog_data):
    assert anonymous_client.get(LIST_URL).status_code == 401


def test_detail_returns_approved_itineraries_and_attractions(client, catalog_data):
    response = client.get(f"{LIST_URL}/{catalog_data['package_id']}")

    assert response.status_code == 200
    body = response.json()
    assert [itinerary["id"] for itinerary in body["itineraries"]] == [
        catalog_data["offered_itinerary_id"],
        catalog_data["second_itinerary_id"],
    ]
    assert {attraction["id"] for attraction in body["attractions"]} == set(
        catalog_data["attraction_ids"].values()
    )
    itinerary = body["itineraries"][0]
    assert itinerary["guide_name"] == "Gil"
    assert itinerary["activity_count"] == 3
    assert itinerary["effort"] == {"low": 1, "medium": 1, "high": 1}
    assert itinerary["rating"] == 3.0
    assert itinerary["days"][0]["date"] == "2026-10-01"
    stop = itinerary["days"][0]["stops"][0]
    assert stop["order"] == 1
    assert stop["start_time"] == "09:00:00"
    assert stop["activity_name"] == "City walk"
    assert stop["attraction_id"] == catalog_data["attraction_ids"]["sierra"]
    assert stop["attraction_name"] == "Sierra"
    assert stop["activity_type_code"] == "catalog"
    assert stop["effort_level"] == 2
    assert stop["duration_minutes"] == 90


@pytest.mark.parametrize("key", ["validated_package_id", "empty_package_id"])
def test_detail_hides_packages_that_are_not_offered(client, catalog_data, key):
    response = client.get(f"{LIST_URL}/{catalog_data[key]}")

    assert response.status_code == 404
    assert response.json() == {"detail": "Package not available"}


def test_detail_returns_404_for_unknown_package(client, catalog_data):
    response = client.get(f"{LIST_URL}/999")

    assert response.status_code == 404
    assert response.json() == {"detail": "Package not available"}


def test_detail_requires_authentication(anonymous_client, catalog_data):
    response = anonymous_client.get(f"{LIST_URL}/{catalog_data['package_id']}")

    assert response.status_code == 401
