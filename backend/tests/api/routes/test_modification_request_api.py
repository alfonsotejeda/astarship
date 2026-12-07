"""Tests for the top-level modification request API used by the Requests screen."""

from app.models.status import ItineraryStatus

GUIDE_EMAIL = "gil@example.com"


def _create_guide(client, email="eva@example.com", name="Eva") -> int:
    return client.post(
        "/api/users",
        json={
            "name": name,
            "role": "guide",
            "email": email,
            "password": "x",
            "specialty": "history",
        },
    ).json()["id"]


def _authorize(client, package_id: int, guide_id: int) -> None:
    response = client.put(
        f"/api/authorizations/packages/{package_id}/guides/{guide_id}", json={}
    )
    assert response.status_code in (200, 201)


def _ask(client, as_user, itinerary_id, tourist_id, **payload):
    payload.setdefault("description", "Swap the museum")
    payload.setdefault("activity_ids", [])
    payload.setdefault("support_guide_id", None)
    with as_user(tourist_id):
        return client.post(
            "/api/modification-requests",
            json={"itinerary_id": itinerary_id, **payload},
        )


def test_tourist_creates_a_request_with_the_names_the_screen_shows(client, as_user, visit_scenario):
    activity_id = visit_scenario["activity_ids"][0]

    response = _ask(
        client,
        as_user,
        visit_scenario["itinerary_id"],
        visit_scenario["tourist_id"],
        activity_ids=[activity_id],
    )

    assert response.status_code == 201
    body = response.json()
    assert body["id"] > 0
    assert body["itinerary_id"] == visit_scenario["itinerary_id"]
    assert body["package_name"] == "Andes"
    assert body["tourist_name"] == "Ada"
    assert body["guide_name"] == "Gil"
    assert body["support_guide_name"] is None
    assert body["is_support"] is False
    assert body["activity_names"] == ["Museum"]
    assert body["status"] == "requested"
    assert body["result"] is None
    assert body["new_itinerary_id"] is None


def test_a_tourist_without_the_assignment_gets_404(client, as_user, visit_scenario):
    response = _ask(
        client,
        as_user,
        visit_scenario["itinerary_id"],
        visit_scenario["stranger_id"],
    )

    assert response.status_code == 404


def test_creating_a_request_requires_the_tourist_role(client, visit_scenario):
    response = client.post(
        "/api/modification-requests",
        json={
            "itinerary_id": visit_scenario["itinerary_id"],
            "activity_ids": [],
            "description": "Swap it",
            "support_guide_id": None,
        },
    )

    assert response.status_code == 403


def test_creating_a_request_rejects_an_activity_outside_the_itinerary(
    client, as_user, visit_scenario
):
    response = _ask(
        client,
        as_user,
        visit_scenario["itinerary_id"],
        visit_scenario["tourist_id"],
        activity_ids=[visit_scenario["outside_activity_id"]],
    )

    assert response.status_code == 422


def test_a_tourist_only_lists_their_own_requests(client, as_user, visit_scenario):
    _ask(client, as_user, visit_scenario["itinerary_id"], visit_scenario["tourist_id"])

    with as_user(visit_scenario["tourist_id"]):
        mine = client.get("/api/modification-requests")
    with as_user(visit_scenario["other_tourist_id"]):
        others = client.get("/api/modification-requests")

    assert mine.status_code == 200
    assert len(mine.json()) == 1
    assert mine.json()[0]["tourist_name"] == "Ada"
    assert others.status_code == 200
    assert others.json() == []


def test_a_guide_lists_the_requests_they_handle(client, as_user, visit_scenario, itinerary_owners):
    _ask(client, as_user, visit_scenario["itinerary_id"], visit_scenario["tourist_id"])
    guide_id = itinerary_owners["guide_id"]

    with as_user(guide_id):
        response = client.get("/api/modification-requests")

    assert response.status_code == 200
    assert [item["tourist_name"] for item in response.json()] == ["Ada"]


def test_support_guides_are_the_other_guides_of_the_package(
    client, as_user, visit_scenario, itinerary_owners
):
    support_id = _create_guide(client)
    _authorize(client, itinerary_owners["package_id"], support_id)

    with as_user(visit_scenario["tourist_id"]):
        response = client.get(
            f"/api/me/assignments/{visit_scenario['itinerary_id']}/support-guides"
        )

    assert response.status_code == 200
    assert response.json() == [{"id": support_id, "name": "Eva", "specialty": "history"}]


def test_support_guides_require_an_assignment(client, as_user, visit_scenario):
    with as_user(visit_scenario["stranger_id"]):
        response = client.get(
            f"/api/me/assignments/{visit_scenario['itinerary_id']}/support-guides"
        )

    assert response.status_code == 404


def test_requesting_support_assigns_it_to_the_extra_guide(
    client, as_user, visit_scenario, itinerary_owners
):
    support_id = _create_guide(client)
    _authorize(client, itinerary_owners["package_id"], support_id)

    response = _ask(
        client,
        as_user,
        visit_scenario["itinerary_id"],
        visit_scenario["tourist_id"],
        support_guide_id=support_id,
    )

    assert response.status_code == 201
    assert response.json()["guide_name"] == "Gil"
    assert response.json()["support_guide_name"] == "Eva"
    assert response.json()["is_support"] is False

    with as_user(support_id):
        listed = client.get("/api/modification-requests").json()
    assert listed[0]["is_support"] is True


def test_requesting_the_assigned_guide_as_support_returns_422(
    client, as_user, visit_scenario, itinerary_owners
):
    response = _ask(
        client,
        as_user,
        visit_scenario["itinerary_id"],
        visit_scenario["tourist_id"],
        support_guide_id=itinerary_owners["guide_id"],
    )

    assert response.status_code == 422


def test_guide_resolves_a_request_and_records_the_replacement(
    client, as_user, visit_scenario, itinerary_owners, create_itinerary
):
    created = _ask(
        client, as_user, visit_scenario["itinerary_id"], visit_scenario["tourist_id"]
    ).json()
    replacement_id = create_itinerary(status=ItineraryStatus.APPROVED)

    with as_user(itinerary_owners["guide_id"]):
        response = client.patch(
            f"/api/modification-requests/{created['id']}",
            json={
                "status": "resolved",
                "result": "Moved to day 2",
                "new_itinerary_id": replacement_id,
                "notify_tourist": True,
            },
        )

    assert response.status_code == 200
    assert response.json()["status"] == "resolved"
    assert response.json()["result"] == "Moved to day 2"
    assert response.json()["new_itinerary_id"] == replacement_id


def test_closing_a_request_without_a_result_returns_422(
    client, as_user, visit_scenario, itinerary_owners
):
    created = _ask(
        client, as_user, visit_scenario["itinerary_id"], visit_scenario["tourist_id"]
    ).json()

    with as_user(itinerary_owners["guide_id"]):
        response = client.patch(
            f"/api/modification-requests/{created['id']}", json={"status": "denied"}
        )

    assert response.status_code == 422


def test_a_closed_request_cannot_be_updated_again(
    client, as_user, visit_scenario, itinerary_owners
):
    created = _ask(
        client, as_user, visit_scenario["itinerary_id"], visit_scenario["tourist_id"]
    ).json()
    with as_user(itinerary_owners["guide_id"]):
        client.patch(
            f"/api/modification-requests/{created['id']}",
            json={"status": "denied", "result": "Not possible"},
        )
        response = client.patch(
            f"/api/modification-requests/{created['id']}",
            json={"status": "in_progress"},
        )

    assert response.status_code == 409


def test_another_guide_cannot_update_the_request(
    client, as_user, visit_scenario
):
    created = _ask(
        client, as_user, visit_scenario["itinerary_id"], visit_scenario["tourist_id"]
    ).json()
    other_guide_id = _create_guide(client, "other@example.com", "Other")

    with as_user(other_guide_id):
        response = client.patch(
            f"/api/modification-requests/{created['id']}",
            json={"status": "in_progress"},
        )

    assert response.status_code == 403


def test_updating_an_unknown_request_returns_404(client, as_user, itinerary_owners):
    with as_user(itinerary_owners["guide_id"]):
        response = client.patch(
            "/api/modification-requests/999999", json={"status": "in_progress"}
        )

    assert response.status_code == 404


def test_a_non_request_role_cannot_list_requests(client):
    response = client.get("/api/modification-requests")

    assert response.status_code == 403


def test_a_blank_description_is_rejected(client, as_user, visit_scenario):
    response = _ask(
        client,
        as_user,
        visit_scenario["itinerary_id"],
        visit_scenario["tourist_id"],
        description="   ",
    )

    assert response.status_code == 422


def test_the_result_is_trimmed_when_closing(client, as_user, visit_scenario, itinerary_owners):
    created = _ask(
        client, as_user, visit_scenario["itinerary_id"], visit_scenario["tourist_id"]
    ).json()

    with as_user(itinerary_owners["guide_id"]):
        response = client.patch(
            f"/api/modification-requests/{created['id']}",
            json={"status": "resolved", "result": "  Moved to day 2  "},
        )

    assert response.status_code == 200
    assert response.json()["result"] == "Moved to day 2"


def test_the_assigned_guide_also_sees_a_request_asked_to_a_support_guide(
    client, as_user, visit_scenario, itinerary_owners
):
    support_id = _create_guide(client)
    _authorize(client, itinerary_owners["package_id"], support_id)
    _ask(
        client,
        as_user,
        visit_scenario["itinerary_id"],
        visit_scenario["tourist_id"],
        support_guide_id=support_id,
    )

    with as_user(itinerary_owners["guide_id"]):
        listed = client.get("/api/modification-requests").json()

    assert [item["support_guide_name"] for item in listed] == ["Eva"]
    assert listed[0]["is_support"] is False


def test_a_pending_replacement_is_rejected(
    client, as_user, visit_scenario, itinerary_owners, create_itinerary
):
    created = _ask(
        client, as_user, visit_scenario["itinerary_id"], visit_scenario["tourist_id"]
    ).json()
    pending_id = create_itinerary(status=ItineraryStatus.PENDING)

    with as_user(itinerary_owners["guide_id"]):
        response = client.patch(
            f"/api/modification-requests/{created['id']}",
            json={
                "status": "resolved",
                "result": "Moved",
                "new_itinerary_id": pending_id,
            },
        )

    assert response.status_code == 422
