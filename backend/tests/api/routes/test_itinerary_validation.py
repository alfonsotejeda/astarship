"""Tests for the itinerary validation routes."""

from datetime import UTC, date, datetime

import pytest

from app.models.authorization import Authorization
from app.models.itinerary import Itinerary
from app.models.itinerary_validation import ItineraryValidation
from app.models.package import Package
from app.models.status import ItineraryStatus
from app.models.user.admin import Admin
from app.models.user.guide import Guide
from app.models.user.operations_manager import OperationsManager
from app.models.user.user import User

API = "/api"  # drop "/api" if your other routes do not use it


def url(itinerary_id: int) -> str:
    """Return the validations URL of an itinerary."""
    return f"{API}/itineraries/{itinerary_id}/validations"


def make_guide(db_session, number: int) -> Guide:
    """Create a user and the guide that extends it."""
    user = User(
        name=f"Guide {number}",
        email=f"guide{number}@test.com",
        password_hash="hash",
    )
    db_session.add(user)
    db_session.flush()
    guide = Guide(id=user.id, specialty="History")
    db_session.add(guide)
    db_session.flush()
    return guide


def make_admin(db_session) -> Admin:
    """Create a user and the admin that extends it."""
    user = User(name="Admin", email="admin@test.com", password_hash="hash")
    db_session.add(user)
    db_session.flush()
    admin = Admin(id=user.id)
    db_session.add(admin)
    db_session.flush()
    return admin


@pytest.fixture
def sample_data(db_session):
    """Create a package, three guides and two itineraries."""
    g1, g2, creator = (make_guide(db_session, n) for n in (1, 2, 3))
    admin = make_admin(db_session)
    package = Package(name="Havana", destination="Cuba", admin_id=admin.id)
    db_session.add(package)
    db_session.flush()

    def itinerary():
        return Itinerary(
            creation_date=date(2026, 10, 1),
            activity_count=3,
            package_id=package.id,
            guide_id=creator.id,
        )

    with_validations = itinerary()
    empty = itinerary()
    db_session.add_all([with_validations, empty])
    db_session.flush()

    db_session.add_all(
        [
            ItineraryValidation(
                itinerary_id=with_validations.id,
                guide_id=g2.id,
                validation_date=datetime(2026, 10, 2, 10, 0, tzinfo=UTC),
                result=False,
                observations="Too long",
            ),
            ItineraryValidation(
                itinerary_id=with_validations.id,
                guide_id=g1.id,
                validation_date=datetime(2026, 10, 1, 10, 0, tzinfo=UTC),
                result=True,
            ),
        ]
    )
    db_session.commit()
    return {
        "g1": g1, "g2": g2, "creator": creator, "package": package,
        "with_validations": with_validations, "empty": empty,
    }  # fmt: skip


def authorize(db_session, guide, package, can_validate=True):
    """Grant a guide the right to validate itineraries of a package."""
    db_session.add(
        Authorization(guide_id=guide.id, package_id=package.id, can_validate=can_validate)
    )
    db_session.commit()


# ---------- GET /itineraries/{id}/validations ----------


def test_list_validations_oldest_first(client, sample_data):
    """The validations are returned ordered by date."""
    d = sample_data

    response = client.get(url(d["with_validations"].id))

    assert response.status_code == 200
    body = response.json()
    assert [item["guide_id"] for item in body] == [d["g1"].id, d["g2"].id]
    assert [item["result"] for item in body] == [True, False]
    assert body[1]["observations"] == "Too long"
    assert body[0]["observations"] is None
    assert {"itinerary_id", "guide_id", "validation_date", "result"} <= set(body[0])


def test_list_validations_empty(client, sample_data):
    """An itinerary without validations returns an empty list."""
    response = client.get(url(sample_data["empty"].id))

    assert response.status_code == 200
    assert response.json() == []


def test_list_validations_itinerary_not_found(client, sample_data):
    """An unknown itinerary returns 404."""
    response = client.get(url(99999))

    assert response.status_code == 404
    assert "itinerary not found" in response.json()["detail"].lower()


# ---------- POST /itineraries/{id}/validations ----------


APPROVE = {"result": "approve"}


def make_manager(db_session) -> OperationsManager:
    """Create a user and the operations manager that extends it."""
    user = User(name="Olga", email="olga@test.com", password_hash="hash")
    db_session.add(user)
    db_session.flush()
    manager = OperationsManager(id=user.id)
    db_session.add(manager)
    db_session.commit()
    return manager


def test_review_itinerary_not_found(client, as_user, sample_data):
    """An unknown itinerary returns 404."""
    with as_user(sample_data["g1"].id):
        response = client.post(url(99999), json=APPROVE)

    assert response.status_code == 404
    assert "itinerary not found" in response.json()["detail"].lower()


def test_review_by_the_creator(client, as_user, sample_data):
    """The guide who generated the itinerary gets 403."""
    d = sample_data

    with as_user(d["creator"].id):
        response = client.post(url(d["empty"].id), json=APPROVE)

    assert response.status_code == 403
    assert "generated" in response.json()["detail"].lower()


def test_review_by_a_role_that_does_not_review(client, sample_data):
    """Neither the admin nor a tourist reviews itineraries."""
    response = client.post(url(sample_data["empty"].id), json=APPROVE)

    assert response.status_code == 403


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"result": True},
        {"result": "texto"},
        {"result": "reject"},
        {"result": "redo", "observations": "   "},
    ],
)
def test_review_invalid_payload(client, as_user, sample_data, payload):
    """A missing or unknown decision, or a rejection without observations, returns 422."""
    with as_user(sample_data["g1"].id):
        response = client.post(url(sample_data["empty"].id), json=payload)

    assert response.status_code == 422


# ---------- POST cases that need an Authorization ----------


def test_guide_approval_validates_and_returns_the_detail(
    client, as_user, db_session, sample_data
):
    """A guide's approval returns 201, the updated detail and marks it as validated."""
    d = sample_data
    authorize(db_session, d["g1"], d["package"])

    with as_user(d["g1"].id):
        response = client.post(
            url(d["empty"].id), json={"result": "approve", "observations": "Looks good"}
        )

    assert response.status_code == 201
    body = response.json()
    assert body["id"] == d["empty"].id
    assert body["status"] == "validated"
    assert body["package_name"] == "Havana"
    assert body["is_mine"] is False
    validations = client.get(url(d["empty"].id)).json()
    assert [(v["guide_id"], v["result"], v["observations"]) for v in validations] == [
        (d["g1"].id, True, "Looks good")
    ]


@pytest.mark.parametrize("decision", ["reject", "redo"])
def test_guide_rejection_rejects_the_itinerary(
    client, as_user, db_session, sample_data, decision
):
    """Rejecting or asking for another itinerary marks it as rejected."""
    d = sample_data
    authorize(db_session, d["g1"], d["package"])

    with as_user(d["g1"].id):
        response = client.post(
            url(d["empty"].id), json={"result": decision, "observations": "Too long"}
        )

    assert response.status_code == 201
    assert response.json()["status"] == "rejected"
    assert [v["result"] for v in client.get(url(d["empty"].id)).json()] == [False]


def test_guide_review_of_a_validated_itinerary(client, as_user, db_session, sample_data):
    """An itinerary that is no longer pending returns 409 to a guide."""
    d = sample_data
    authorize(db_session, d["g1"], d["package"])
    d["empty"].status = ItineraryStatus.VALIDATED
    db_session.commit()

    with as_user(d["g1"].id):
        response = client.post(url(d["empty"].id), json=APPROVE)

    assert response.status_code == 409
    assert "pending" in response.json()["detail"].lower()


def test_guide_review_without_authorization(client, as_user, sample_data):
    """A guide without authorization on the package gets 403."""
    d = sample_data

    with as_user(d["g1"].id):
        response = client.post(url(d["empty"].id), json=APPROVE)

    assert response.status_code == 403
    assert "cannot validate" in response.json()["detail"].lower()


def test_guide_review_without_can_validate(client, as_user, db_session, sample_data):
    """An authorization with can_validate=False is not enough."""
    d = sample_data
    authorize(db_session, d["g1"], d["package"], can_validate=False)

    with as_user(d["g1"].id):
        response = client.post(url(d["empty"].id), json=APPROVE)

    assert response.status_code == 403


# ---------- POST as the operations manager ----------


def test_manager_approval_approves_a_validated_itinerary(
    client, as_user, db_session, sample_data
):
    """The manager's approval records it and marks the itinerary as approved."""
    d = sample_data
    manager = make_manager(db_session)
    d["empty"].status = ItineraryStatus.VALIDATED
    db_session.commit()

    with as_user(manager.id):
        response = client.post(url(d["empty"].id), json=APPROVE)

    assert response.status_code == 201
    assert response.json()["status"] == "approved"
    approvals = client.get(f"{API}/itineraries/{d['empty'].id}/approvals").json()
    assert [(a["manager_id"], a["result"]) for a in approvals] == [(manager.id, "approved")]


@pytest.mark.parametrize("decision", ["reject", "redo"])
def test_manager_rejection_rejects_the_itinerary(
    client, as_user, db_session, sample_data, decision
):
    """The manager rejecting or asking for another itinerary marks it as rejected."""
    d = sample_data
    manager = make_manager(db_session)
    d["empty"].status = ItineraryStatus.VALIDATED
    db_session.commit()

    with as_user(manager.id):
        response = client.post(
            url(d["empty"].id), json={"result": decision, "observations": "Too long"}
        )

    assert response.status_code == 201
    assert response.json()["status"] == "rejected"


def test_manager_review_of_a_pending_itinerary(client, as_user, db_session, sample_data):
    """The manager can only review an itinerary a guide already validated."""
    manager = make_manager(db_session)

    with as_user(manager.id):
        response = client.post(url(sample_data["empty"].id), json=APPROVE)

    assert response.status_code == 409
    assert "validated" in response.json()["detail"].lower()