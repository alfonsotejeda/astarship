"""Tests for submit and review-history routes (RF-19/RF-21)."""

import pytest

from app.models.itinerary import Itinerary
from app.models.status import ItineraryStatus

SUBMIT_URL = "/api/itineraries/{}/submit"


def _create_guide(client, email, name="Guide") -> int:
    return client.post(
        "/api/users",
        json={
            "name": name,
            "role": "guide",
            "email": email,
            "password": "x",
            "specialty": "History",
        },
    ).json()["id"]


def _create_manager(client) -> int:
    return client.post(
        "/api/users",
        json={
            "name": "Olga",
            "role": "operations_manager",
            "email": "olga@example.com",
            "password": "x",
        },
    ).json()["id"]


def _authorize(client, package_id, guide_id, *, can_generate=True, can_validate=False) -> None:
    response = client.put(
        f"/api/authorizations/packages/{package_id}/guides/{guide_id}",
        json={"can_generate": can_generate, "can_validate": can_validate},
    )
    assert response.status_code in (200, 201)


def test_creator_can_submit_and_reads_back_submitted_date(
    client, as_user, itinerary_owners, create_itinerary
):
    itinerary_id = create_itinerary()

    with as_user(itinerary_owners["guide_id"]):
        response = client.post(SUBMIT_URL.format(itinerary_id))

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "pending"
    assert body["submitted_date"] is not None
    assert client.get(f"/api/itineraries/{itinerary_id}").json()["submitted_date"] == body[
        "submitted_date"
    ]


def test_another_authorized_guide_can_submit(client, as_user, itinerary_owners, create_itinerary):
    itinerary_id = create_itinerary()
    other_guide = _create_guide(client, "other@example.com")
    _authorize(client, itinerary_owners["package_id"], other_guide)

    with as_user(other_guide):
        response = client.post(SUBMIT_URL.format(itinerary_id))

    assert response.status_code == 200
    assert client.get(f"/api/itineraries/{itinerary_id}").json()["guide_id"] == itinerary_owners[
        "guide_id"
    ]


@pytest.mark.parametrize("role", ["guide", "tourist", "admin"])
def test_unauthorized_users_cannot_submit(
    client, as_user, itinerary_owners, create_itinerary, role
):
    itinerary_id = create_itinerary()
    if role == "guide":
        user_id = _create_guide(client, "stranger@example.com")
    elif role == "tourist":
        user_id = client.post(
            "/api/users",
            json={
                "name": "Ada",
                "role": "tourist",
                "email": "ada@example.com",
                "password": "x",
                "age": 30,
            },
        ).json()["id"]
    else:
        user_id = client.post(
            "/api/users",
            json={
                "name": "Owen",
                "role": "admin",
                "email": "admin2@example.com",
                "password": "x",
            },
        ).json()["id"]

    with as_user(user_id):
        response = client.post(SUBMIT_URL.format(itinerary_id))

    assert response.status_code == 403


@pytest.mark.parametrize("status", [ItineraryStatus.VALIDATED, ItineraryStatus.APPROVED])
def test_reviewed_itineraries_cannot_be_submitted(
    client, as_user, itinerary_owners, create_itinerary, status
):
    itinerary_id = create_itinerary(status=status)

    with as_user(itinerary_owners["guide_id"]):
        response = client.post(SUBMIT_URL.format(itinerary_id))

    assert response.status_code == 409
    assert response.json() == {"detail": "Only pending itineraries can be submitted"}


def test_submit_twice_returns_409(client, as_user, itinerary_owners, create_itinerary):
    itinerary_id = create_itinerary()

    with as_user(itinerary_owners["guide_id"]):
        assert client.post(SUBMIT_URL.format(itinerary_id)).status_code == 200
        response = client.post(SUBMIT_URL.format(itinerary_id))

    assert response.status_code == 409
    assert response.json() == {"detail": "Itinerary already submitted"}


def test_submit_unknown_itinerary_returns_404(client, as_user, itinerary_owners):
    with as_user(itinerary_owners["guide_id"]):
        response = client.post(SUBMIT_URL.format(999))

    assert response.status_code == 404
    assert response.json() == {"detail": "Itinerary not found"}


def test_submit_requires_authentication(anonymous_client, create_itinerary):
    itinerary_id = create_itinerary()

    assert anonymous_client.post(SUBMIT_URL.format(itinerary_id)).status_code == 401


@pytest.fixture
def submitted_and_validated(client, as_user, itinerary_owners, create_itinerary):
    """Submit as the author, validate as another guide and return the ids and roles."""
    itinerary_id = create_itinerary()
    reviewer_id = _create_guide(client, "reviewer@example.com", "Rosa")
    _authorize(
        client,
        itinerary_owners["package_id"],
        reviewer_id,
        can_generate=False,
        can_validate=True,
    )
    manager_id = _create_manager(client)

    with as_user(itinerary_owners["guide_id"]):
        assert client.post(SUBMIT_URL.format(itinerary_id)).status_code == 200
    with as_user(reviewer_id):
        response = client.post(
            f"/api/itineraries/{itinerary_id}/validations",
            json={"guide_id": reviewer_id, "result": True, "observations": "Cumple"},
        )
    assert response.status_code == 201
    return {"itinerary_id": itinerary_id, "reviewer_id": reviewer_id, "manager_id": manager_id}


def test_review_history_returns_real_validations_and_approvals(
    client, as_user, submitted_and_validated
):
    itinerary_id = submitted_and_validated["itinerary_id"]
    reviewer_id = submitted_and_validated["reviewer_id"]
    manager_id = submitted_and_validated["manager_id"]

    with as_user(manager_id):
        response = client.post(
            f"/api/itineraries/{itinerary_id}/approvals",
            json={"manager_id": manager_id, "result": "approved", "observations": None},
        )
    assert response.status_code == 201

    with as_user(reviewer_id):
        reviews = client.get("/api/reviews", params={"reviewer": "me", "days": 30})
    assert reviews.status_code == 200
    assert reviews.json() == [
        {
            "itinerary_id": itinerary_id,
            "package_name": "Andes",
            "guide_name": "Gil",
            "review_date": reviews.json()[0]["review_date"],
            "result": "validated",
            "observations": "Cumple",
        }
    ]

    with as_user(manager_id):
        reviews = client.get("/api/reviews", params={"reviewer": "me", "days": 30})
    assert reviews.status_code == 200
    assert [review["result"] for review in reviews.json()] == ["approved"]


def test_manager_sees_validated_itinerary_in_review_queue(
    client, as_user, submitted_and_validated
):
    manager_id = submitted_and_validated["manager_id"]

    with as_user(manager_id):
        response = client.get("/api/itineraries/review-queue")

    assert response.status_code == 200
    assert [item["id"] for item in response.json()] == [submitted_and_validated["itinerary_id"]]


def test_guide_review_queue_only_lists_submitted_drafts(
    client, as_user, itinerary_owners, create_itinerary
):
    itinerary_id = create_itinerary()
    reviewer_id = _create_guide(client, "validator@example.com", "Vera")
    _authorize(
        client,
        itinerary_owners["package_id"],
        reviewer_id,
        can_generate=False,
        can_validate=True,
    )

    with as_user(reviewer_id):
        assert client.get("/api/itineraries/review-queue").json() == []

    with as_user(itinerary_owners["guide_id"]):
        assert client.post(SUBMIT_URL.format(itinerary_id)).status_code == 200

    with as_user(reviewer_id):
        response = client.get("/api/itineraries/review-queue")

    assert response.status_code == 200
    assert [item["id"] for item in response.json()] == [itinerary_id]


def test_review_history_rejects_other_reviewers(client, as_user, submitted_and_validated):
    with as_user(submitted_and_validated["reviewer_id"]):
        response = client.get("/api/reviews", params={"reviewer": "1"})

    assert response.status_code == 403
    assert response.json() == {"detail": "Only your own reviews are available"}


def test_review_history_validates_days(client, as_user, submitted_and_validated):
    with as_user(submitted_and_validated["reviewer_id"]):
        response = client.get("/api/reviews", params={"reviewer": "me", "days": 0})

    assert response.status_code == 422


def test_review_history_requires_authentication(anonymous_client):
    assert anonymous_client.get("/api/reviews").status_code == 401


def test_submitted_itinerary_without_review_is_not_in_manager_queue(
    client, as_user, itinerary_owners, create_itinerary, db_session
):
    itinerary_id = create_itinerary()
    with as_user(itinerary_owners["guide_id"]):
        assert client.post(SUBMIT_URL.format(itinerary_id)).status_code == 200
    assert db_session.get(Itinerary, itinerary_id).status is ItineraryStatus.PENDING

    with as_user(_create_manager(client)):
        response = client.get("/api/itineraries/review-queue")

    assert response.status_code == 200
    assert response.json() == []
