"""Tests for the rating routes of guides and tourists (RF-27/RF-28)."""


def test_guide_lists_the_ratings_of_their_packages(client, as_user, rating_scenario):
    """GET /ratings?guide=me returns the guide's ratings in the frontend contract."""
    with as_user(rating_scenario["guide_id"]):
        response = client.get("/api/ratings", params={"guide": "me"})

    assert response.status_code == 200
    body = response.json()
    assert [(item["activity_name"], item["rating"]) for item in body] == [
        ("Hike", 2),
        ("Museum", 5),
    ]
    assert set(body[0]) == {
        "id",
        "visit_date",
        "tourist_name",
        "package_id",
        "package_name",
        "itinerary_id",
        "activity_id",
        "activity_name",
        "effort_level",
        "rating",
        "comment",
        "is_mine",
    }
    assert body[1]["visit_date"] == "2026-03-01"
    assert body[1]["is_mine"] is True


def test_guide_without_access_gets_an_empty_list(client, as_user, rating_scenario):
    """A guide with no tie to the package does not see its ratings (RNF-10)."""
    with as_user(rating_scenario["other_guide_id"]):
        response = client.get("/api/ratings", params={"guide": "me"})

    assert response.status_code == 200
    assert response.json() == []


def test_ratings_reject_other_guide_filters(client, as_user, rating_scenario):
    """Only guide=me is accepted, so no guide can ask for another one's ratings."""
    with as_user(rating_scenario["guide_id"]):
        response = client.get("/api/ratings", params={"guide": rating_scenario["other_guide_id"]})

    assert response.status_code == 422


def test_ratings_reject_non_guides(client, as_user, rating_scenario):
    """Tourists and admins cannot list the guide ratings."""
    with as_user(rating_scenario["tourist_id"]):
        tourist_response = client.get("/api/ratings", params={"guide": "me"})
    admin_response = client.get("/api/ratings", params={"guide": "me"})

    assert tourist_response.status_code == 403
    assert admin_response.status_code == 403


def test_ratings_require_authentication(anonymous_client):
    """Anonymous calls are rejected."""
    assert anonymous_client.get("/api/ratings").status_code == 401
    assert anonymous_client.get("/api/me/ratings").status_code == 401


def test_tourist_lists_their_ratings_grouped_by_trip(client, as_user, rating_scenario):
    """GET /me/ratings returns the tourist's finished trip with its overall rating."""
    with as_user(rating_scenario["tourist_id"]):
        response = client.get("/api/me/ratings")

    assert response.status_code == 200
    assert response.json() == [
        {
            "itinerary_id": rating_scenario["itinerary_id"],
            "package_name": "Andes",
            "status": "finished",
            "start_date": "2026-03-01",
            "end_date": "2026-03-02",
            "overall": 5.0,
            "activities": [
                {
                    "activity_id": rating_scenario["museum_id"],
                    "activity_name": "Museum",
                    "effort_level": 3,
                    "rating": 5,
                    "comment": "Great",
                }
            ],
        }
    ]


def test_my_ratings_reject_non_tourists(client, as_user, rating_scenario):
    """Guides and admins have no ratings of their own."""
    with as_user(rating_scenario["guide_id"]):
        guide_response = client.get("/api/me/ratings")
    admin_response = client.get("/api/me/ratings")

    assert guide_response.status_code == 403
    assert admin_response.status_code == 403
