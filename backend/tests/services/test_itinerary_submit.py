"""Tests for itinerary submission and review-history services (RF-19/RF-21)."""

from datetime import UTC, datetime, timedelta

import pytest

from app.models.itinerary import Itinerary
from app.models.itinerary_validation import ItineraryValidation
from app.models.status import ApprovalResult, ItineraryStatus
from app.schemas.authorization import AuthorizationUpsert
from app.schemas.itinerary_approval import ItineraryApprovalCreate
from app.schemas.itinerary_validation import ItineraryValidationCreate
from app.schemas.user import GuideCreate, OperationsManagerCreate
from app.services import authorization as authorization_service
from app.services import itinerary as itinerary_service
from app.services import itinerary_approval as approval_service
from app.services import itinerary_validation as validation_service
from app.services import review as review_service
from app.services import user as user_service


def test_submit_sets_date_and_keeps_pending_status(db_session, create_itinerary):
    itinerary = db_session.get(Itinerary, create_itinerary())

    submitted = itinerary_service.submit_itinerary(db_session, itinerary)

    assert submitted.submitted_date == datetime.now().date()
    assert submitted.status is ItineraryStatus.PENDING


@pytest.mark.parametrize(
    "status",
    [ItineraryStatus.VALIDATED, ItineraryStatus.APPROVED, ItineraryStatus.REJECTED],
)
def test_submit_rejects_reviewed_itineraries(db_session, create_itinerary, status):
    itinerary = db_session.get(Itinerary, create_itinerary(status=status))

    with pytest.raises(ValueError, match="Only pending itineraries"):
        itinerary_service.submit_itinerary(db_session, itinerary)
    assert itinerary.submitted_date is None


def test_submit_rejects_an_already_submitted_itinerary(db_session, create_itinerary):
    itinerary = db_session.get(Itinerary, create_itinerary())
    itinerary_service.submit_itinerary(db_session, itinerary)

    with pytest.raises(ValueError, match="already submitted"):
        itinerary_service.submit_itinerary(db_session, itinerary)


@pytest.fixture
def reviewed_data(db_session, itinerary_owners, create_itinerary):
    """A validated itinerary reviewed by a guide and approved by a manager."""
    reviewer = user_service.create_user(
        db_session,
        GuideCreate(
            name="Rosa",
            role="guide",
            email="rosa@example.com",
            password="x",
            specialty="Art",
        ),
    )
    authorization_service.create_authorization(
        db_session,
        itinerary_owners["package_id"],
        reviewer.id,
        AuthorizationUpsert(can_generate=False, can_validate=True),
    )
    manager = user_service.create_user(
        db_session,
        OperationsManagerCreate(
            name="Olga",
            role="operations_manager",
            email="olga@example.com",
            password="x",
        ),
    )
    itinerary_id = create_itinerary()
    validation = validation_service.create_validation(
        itinerary_id,
        ItineraryValidationCreate(
            guide_id=reviewer.id, result=True, observations="Cumple los criterios"
        ),
        db_session,
    )
    approval_service.create_approval(
        db_session,
        db_session.get(Itinerary, itinerary_id),
        ItineraryApprovalCreate(
            manager_id=manager.id, result=ApprovalResult.APPROVED, observations=None
        ),
    )
    return {
        "itinerary_id": itinerary_id,
        "reviewer_id": reviewer.id,
        "manager_id": manager.id,
        "validation_date": validation.validation_date,
    }


def test_review_history_shows_each_decision_to_its_author(db_session, reviewed_data):
    guide_reviews = review_service.list_reviews_by_reviewer(
        db_session, reviewed_data["reviewer_id"], 30
    )
    manager_reviews = review_service.list_reviews_by_reviewer(
        db_session, reviewed_data["manager_id"], 30
    )

    assert [(review.itinerary_id, review.result) for review in guide_reviews] == [
        (reviewed_data["itinerary_id"], ItineraryStatus.VALIDATED)
    ]
    guide_review = guide_reviews[0]
    assert guide_review.package_name == "Andes"
    assert guide_review.guide_name == "Gil"
    assert guide_review.observations == "Cumple los criterios"
    assert [(review.itinerary_id, review.result) for review in manager_reviews] == [
        (reviewed_data["itinerary_id"], ItineraryStatus.APPROVED)
    ]
    assert manager_reviews[0].observations is None


def test_review_history_filters_by_days(db_session, reviewed_data):
    key = (
        reviewed_data["itinerary_id"],
        reviewed_data["reviewer_id"],
        reviewed_data["validation_date"],
    )
    validation = db_session.get(ItineraryValidation, key)
    validation.validation_date = datetime.now(UTC) - timedelta(days=40)
    db_session.commit()

    assert (
        review_service.list_reviews_by_reviewer(db_session, reviewed_data["reviewer_id"], 30) == []
    )
    assert review_service.list_reviews_by_reviewer(
        db_session, reviewed_data["reviewer_id"], 60
    ) != []
