"""Authenticated user-specific routes."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps.auth import require_tourist
from app.db.session import get_db
from app.models.user.user import User
from app.schemas.today import TodayRead
from app.schemas.trip import SupportGuideRead, TripAssignmentDetail, TripAssignmentRead
from app.services import today as today_service
from app.services import trip as trip_service

router = APIRouter(tags=["me"])


@router.get("/me/today", response_model=TodayRead | None)
def read_today(user: User = Depends(require_tourist), db: Session = Depends(get_db)):
    """Return the authenticated tourist's itinerary for the current date."""
    return today_service.get_today(db, user.id)


@router.get("/me/assignments", response_model=list[TripAssignmentRead])
def read_my_assignments(
    user: User = Depends(require_tourist), db: Session = Depends(get_db)
) -> list[dict]:
    """Return every trip assigned to the authenticated tourist (RF-24)."""
    return trip_service.list_my_assignments(db, user.id)


@router.get("/me/assignments/{itinerary_id}", response_model=TripAssignmentDetail)
def read_my_assignment(
    itinerary_id: int,
    user: User = Depends(require_tourist),
    db: Session = Depends(get_db),
) -> dict:
    """Return the detail of one of the authenticated tourist's trips (RF-24)."""
    try:
        return trip_service.get_my_assignment(db, user.id, itinerary_id)
    except LookupError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(error)
        ) from error


@router.get(
    "/me/assignments/{itinerary_id}/support-guides",
    response_model=list[SupportGuideRead],
)
def read_support_guides(
    itinerary_id: int,
    user: User = Depends(require_tourist),
    db: Session = Depends(get_db),
) -> list[dict]:
    """Return the other guides of the package that can support a request (RF-30)."""
    try:
        return trip_service.list_support_guides(db, user.id, itinerary_id)
    except LookupError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(error)
        ) from error
