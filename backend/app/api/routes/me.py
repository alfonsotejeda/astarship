"""Authenticated user-specific routes."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps.auth import get_current_user, require_tourist
from app.api.routes.booking import _to_read
from app.db.session import get_db
from app.models.user.user import User
from app.schemas.booking import BookingRead
from app.schemas.modification_request import SupportGuideRead
from app.schemas.rating import TripRatings
from app.schemas.today import TodayRead
from app.schemas.trip import TripAssignmentDetail, TripAssignmentRead
from app.services import booking as booking_service
from app.services import modification_request as modification_request_service
from app.services import rating as rating_service
from app.services import today as today_service
from app.services import trip as trip_service

router = APIRouter(prefix="/me", tags=["me"])


@router.get("/today", response_model=TodayRead | None)
def read_today(user: User = Depends(require_tourist), db: Session = Depends(get_db)):
    """Return the authenticated tourist's itinerary for the current date."""
    return today_service.get_today(db, user.id)


@router.get("/ratings", response_model=list[TripRatings])
def read_my_ratings(user: User = Depends(require_tourist), db: Session = Depends(get_db)):
    """Return the authenticated tourist's ratings grouped by each trip received (RF-28)."""
    return rating_service.list_tourist_ratings(db, user.id)


@router.get("/bookings", response_model=list[BookingRead])
def list_my_bookings(
    current_user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[BookingRead]:
    """Return the authenticated user's own bookings, most recent first."""
    bookings = booking_service.list_bookings(
        db, tourist_id=current_user.id, descending=True
    )
    return [_to_read(b) for b in bookings]


@router.get("/assignments", response_model=list[TripAssignmentRead])
def read_my_assignments(
    user: User = Depends(require_tourist), db: Session = Depends(get_db)
) -> list[dict]:
    """Return every trip assigned to the authenticated tourist (RF-24)."""
    return trip_service.list_my_assignments(db, user.id)


@router.get("/assignments/{itinerary_id}", response_model=TripAssignmentDetail)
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
    "/assignments/{itinerary_id}/support-guides",
    response_model=list[SupportGuideRead],
)
def list_support_guides(
    itinerary_id: int,
    user: User = Depends(require_tourist),
    db: Session = Depends(get_db),
) -> list[SupportGuideRead]:
    """Return the other guides of the package that can support a request (RF-30)."""
    try:
        return modification_request_service.list_support_guides(db, user.id, itinerary_id)
    except LookupError as error:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(error)) from error
