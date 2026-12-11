"""Assignment routes."""

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps.auth import get_current_user, require_admin, require_tourist
from app.api.deps.rules import forbid_acting_for_others
from app.db.session import get_db
from app.models.assignment import Assignment
from app.models.status import ItineraryStatus
from app.models.user.user import User
from app.schemas.assignment import (
    AssignmentAssign,
    AssignmentAssigned,
    AssignmentCreate,
    AssignmentRead,
    AssignmentUpdate,
)
from app.schemas.today import TodayStopRead
from app.schemas.trip import TripAssignmentDetail, TripRatingUpdate, TripVisitUpdate
from app.services import assignment as assignment_service
from app.services import itinerary as itinerary_service
from app.services import trip as trip_service
from app.services import user as user_service

router = APIRouter(tags=["assignments"])


def _ensure_tourist_exists(db: Session, tourist_id: int) -> None:
    """Raise a 404 if the tourist doesn't exist."""
    if user_service.get_tourist(db, tourist_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tourist not found")


def _get_assignment_or_404( db: Session,
                            itinerary_id: int,
                            tourist_id: int,
                            assignment_date: date) -> Assignment:
    """Return the assignment or raise a 404."""
    assignment = assignment_service.get_assignment(db, itinerary_id, tourist_id, assignment_date)
    if assignment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assignment not found")
    return assignment


@router.get("/itineraries/{itinerary_id}/assignments", response_model=list[AssignmentRead])
def list_assignments(
    itinerary_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[AssignmentRead]:
    """List the tourists an itinerary is assigned to.

    Requiere autenticación; solo puede consultarlo el guía que autorizó el
    itinerario (dueño) o un admin.
    """
    itinerary = itinerary_service.get_itinerary(db, itinerary_id)
    if itinerary is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Itinerary not found")
    forbid_acting_for_others(user, itinerary.guide_id)
    return assignment_service.list_assignments(db, itinerary_id)


@router.get("/users/{tourist_id}/assignments", response_model=list[AssignmentRead])
def list_tourist_assignments(
    tourist_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[AssignmentRead]:
    """List the itineraries assigned to a tourist.

    Requiere autenticación; solo el propio turista o un admin.
    """
    forbid_acting_for_others(user, tourist_id)
    _ensure_tourist_exists(db, tourist_id)
    return assignment_service.list_tourist_assignments(db, tourist_id)


@router.post(
    "/itineraries/{itinerary_id}/assignments",
    response_model=AssignmentAssigned,
    status_code=status.HTTP_201_CREATED,
)
def assign_itinerary(
    itinerary_id: int,
    data: AssignmentAssign,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> AssignmentAssigned:
    """Assign an approved itinerary to several tourists at once.

    Each booking of the package's tourists moves to ``assigned`` with the
    itinerary stamped, so they leave the pending queue.
    """
    itinerary = itinerary_service.get_itinerary(db, itinerary_id)
    if itinerary is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Itinerary not found")
    try:
        assignment_service.check_itinerary_assignable(db, itinerary)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    assigned: list[int] = []
    for tourist_id in data.user_ids:
        _ensure_tourist_exists(db, tourist_id)
        if (
            assignment_service.get_assignment(db, itinerary_id, tourist_id, data.start_date)
            is not None
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT, detail="Itinerary already assigned to tourist"
            )
        try:
            assignment_service.assign_itinerary(
                db, itinerary, tourist_id, admin.id, data.start_date
            )
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
        assigned.append(tourist_id)
    return AssignmentAssigned(itinerary_id=itinerary_id, user_ids=assigned)


@router.post(
    "/itineraries/{itinerary_id}/assignments/{tourist_id}",
    response_model=AssignmentRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_admin)],
)
def create_assignment(
    itinerary_id: int, tourist_id: int, data: AssignmentCreate, db: Session = Depends(get_db)
) -> AssignmentRead:
    """Assign an approved itinerary to a tourist."""
    itinerary = itinerary_service.get_itinerary(db, itinerary_id)
    if itinerary is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Itinerary not found")
    _ensure_tourist_exists(db, tourist_id)
    if user_service.get_admin(db, data.admin_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Admin not found")
    if assignment_service.get_assignment(db, itinerary_id,
                                        tourist_id, data.assignment_date) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Itinerary already assigned to tourist"
        )
    if itinerary.status is not ItineraryStatus.APPROVED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Only approved itineraries can be assigned"
        )
    return assignment_service.create_assignment(db, itinerary_id, tourist_id, data)


@router.patch(
    "/itineraries/{itinerary_id}/assignments/{tourist_id}/{assignment_date}",
    response_model=AssignmentRead
)
def update_assignment(
    itinerary_id: int,
    tourist_id: int,
    assignment_date: date,
    data: AssignmentUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AssignmentRead:
    """Update an assignment, typically for its tourist to advance its status."""
    forbid_acting_for_others(user, tourist_id)
    assignment = _get_assignment_or_404(db, itinerary_id, tourist_id, assignment_date)
    return assignment_service.update_assignment(db, assignment, data)


@router.put(
    "/assignments/{itinerary_id}/{user_id}/visits/{activity_id}",
    response_model=TodayStopRead,
)
def record_trip_visit(
    itinerary_id: int,
    user_id: int,
    activity_id: int,
    data: TripVisitUpdate,
    user: User = Depends(require_tourist),
    db: Session = Depends(get_db),
) -> dict:
    """Create, update or remove the tourist's visit to one activity (RF-25)."""
    forbid_acting_for_others(user, user_id)
    try:
        return trip_service.record_visit(db, user_id, itinerary_id, activity_id, data)
    except LookupError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(error)
        ) from error


@router.patch(
    "/assignments/{itinerary_id}/{user_id}",
    response_model=TripAssignmentDetail,
)
def rate_trip(
    itinerary_id: int,
    user_id: int,
    data: TripRatingUpdate,
    user: User = Depends(require_tourist),
    db: Session = Depends(get_db),
) -> dict:
    """Rate a finished trip (RF-26)."""
    forbid_acting_for_others(user, user_id)
    try:
        return trip_service.rate_trip(db, user_id, itinerary_id, data)
    except LookupError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(error)
        ) from error
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=str(error)
        ) from error


@router.delete(
    "/itineraries/{itinerary_id}/assignments/{tourist_id}/{assignment_date}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_admin)],
)
def delete_assignment(  itinerary_id: int,
                        tourist_id: int,
                        assignment_date: date,
                        db: Session = Depends(get_db)) -> None:
    """Remove an itinerary from a tourist."""
    assignment = _get_assignment_or_404(db, itinerary_id, tourist_id, assignment_date)
    assignment_service.delete_assignment(db, assignment)
