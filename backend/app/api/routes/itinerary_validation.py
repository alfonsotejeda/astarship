"""Itinerary validation routes."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps.auth import get_current_user
from app.db.session import get_db
from app.models.itinerary_validation import ItineraryValidation
from app.models.status import ApprovalResult, ItineraryStatus
from app.models.user.user import User, UserRole
from app.schemas.itinerary import ItineraryDetail
from app.schemas.itinerary_approval import ItineraryApprovalCreate
from app.schemas.itinerary_validation import (
    ItineraryReviewCreate,
    ItineraryValidationCreate,
    ItineraryValidationRead,
    ReviewDecision,
)
from app.services import itinerary as itinerary_service
from app.services import itinerary_approval as approval_service
from app.services import itinerary_read
from app.services import itinerary_validation as service

router = APIRouter(
    prefix="/itineraries/{itinerary_id}/validations",
    tags=["itinerary validations"],
)


@router.get("", response_model=list[ItineraryValidationRead])
def list_validations(itinerary_id: int, db: Session = Depends(get_db)) -> list[ItineraryValidation]:
    """Return the validations of an itinerary, oldest first."""
    try:
        return service.validations_by_itinerary(itinerary_id, db)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("", response_model=ItineraryDetail, status_code=status.HTTP_201_CREATED)
def review_itinerary(
    itinerary_id: int,
    data: ItineraryReviewCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ItineraryDetail:
    """Review an itinerary as the authenticated user and return it updated.

    A guide with CanValidate validates a pending itinerary (RN-07); the operations manager
    approves or rejects a validated one. Asking for another itinerary rejects this one.
    """
    approved = data.result is ReviewDecision.APPROVE
    if user.role is UserRole.GUIDE:
        validation = ItineraryValidationCreate(
            guide_id=user.id, result=approved, observations=data.observations
        )
        try:
            service.create_validation(itinerary_id, validation, db)
        except LookupError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
    elif user.role is UserRole.OPERATIONS_MANAGER:
        itinerary = itinerary_service.get_itinerary(db, itinerary_id)
        if itinerary is None:
            raise HTTPException(status_code=404, detail="Itinerary not found")
        if itinerary.status is not ItineraryStatus.VALIDATED:
            raise HTTPException(
                status_code=409, detail="Only validated itineraries can be approved"
            )
        approval = ItineraryApprovalCreate(
            manager_id=user.id,
            result=ApprovalResult.APPROVED if approved else ApprovalResult.REJECTED,
            observations=data.observations,
        )
        approval_service.create_approval(db, itinerary, approval)
    else:
        raise HTTPException(
            status_code=403, detail="Only guides and operations managers review itineraries"
        )
    itinerary = itinerary_service.get_itinerary(db, itinerary_id)
    return itinerary_read.get_detail(db, itinerary, user)
