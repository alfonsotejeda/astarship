"""ModificationRequest routes."""

from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps.auth import get_current_user, require_guide, require_role, require_tourist
from app.api.deps.rules import forbid_acting_for_others
from app.db.session import get_db
from app.models.modification_request import ModificationRequest
from app.models.user.user import User, UserRole
from app.schemas.modification_request import (
    ModificationRequestAsk,
    ModificationRequestCreate,
    ModificationRequestDetail,
    ModificationRequestRead,
    ModificationRequestUpdate,
)
from app.services import assignment as assignment_service
from app.services import modification_request as modification_request_service
from app.services import user as user_service

router = APIRouter(tags=["modification requests"])


def _ensure_assignment_exists(
    db: Session,
    itinerary_id: int,
    tourist_id: int,
    assignment_date: date,
) -> None:
    """Raise a 404 if the assignment doesn't exist."""
    if assignment_service.get_assignment(db, itinerary_id, tourist_id, assignment_date) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assignment not found")


def _get_modification_request_or_404(
    db: Session,
    itinerary_id: int,
    tourist_id: int,
    assignment_date: date,
    guide_id: int,
    request_date: datetime,
) -> ModificationRequest:
    """Return the modification request or raise a 404."""
    modification_request = modification_request_service.get_modification_request(
        db, itinerary_id, tourist_id, assignment_date, guide_id, request_date
    )
    if modification_request is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Modification request not found"
        )
    return modification_request


@router.get(
    "/modification-requests",
    response_model=list[ModificationRequestDetail],
)
def list_my_modification_requests(
    user: User = Depends(require_role(UserRole.TOURIST, UserRole.GUIDE)),
    db: Session = Depends(get_db),
) -> list[ModificationRequestDetail]:
    """List the requests of the authenticated tourist or guide, scoped by role (RNF-10)."""
    return [
        modification_request_service.to_detail(db, modification_request, user.id)
        for modification_request in modification_request_service.list_requests_for_user(db, user)
    ]


@router.post(
    "/modification-requests",
    response_model=ModificationRequestDetail,
    status_code=status.HTTP_201_CREATED,
)
def ask_for_modification(
    data: ModificationRequestAsk,
    user: User = Depends(require_tourist),
    db: Session = Depends(get_db),
) -> ModificationRequestDetail:
    """Create the request sent from the tourist screen."""
    try:
        modification_request = modification_request_service.create_for_tourist(db, user.id, data)
    except LookupError as error:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(error)
        ) from error
    return modification_request_service.to_detail(db, modification_request, user.id)


@router.patch(
    "/modification-requests/{modification_request_id}",
    response_model=ModificationRequestDetail,
)
def update_my_modification_request(
    modification_request_id: int,
    data: ModificationRequestUpdate,
    user: User = Depends(require_guide),
    db: Session = Depends(get_db),
) -> ModificationRequestDetail:
    """Update a request handled by the authenticated guide."""
    modification_request = modification_request_service.get_modification_request_by_id(
        db, modification_request_id
    )
    if modification_request is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Modification request not found"
        )
    try:
        modification_request = modification_request_service.update_for_guide(
            db, modification_request, user.id, data
        )
    except PermissionError as error:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(error)) from error
    except modification_request_service.ModificationRequestConflict as error:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(error)) from error
    except LookupError as error:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(error)
        ) from error
    return modification_request_service.to_detail(db, modification_request, user.id)


@router.get(
    "/itineraries/{itinerary_id}/assignments/{tourist_id}/{assignment_date}/modification-requests",
    response_model=list[ModificationRequestRead],
)
def list_modification_requests(
    itinerary_id: int, tourist_id: int, assignment_date: date, db: Session = Depends(get_db)
) -> list[ModificationRequestRead]:
    """List the modification requests of an assignment."""
    _ensure_assignment_exists(db, itinerary_id, tourist_id, assignment_date)
    return modification_request_service.list_modification_requests(
        db, itinerary_id, tourist_id, assignment_date
    )


@router.get("/users/{guide_id}/modification-requests", response_model=list[ModificationRequestRead])
def list_guide_modification_requests(
    guide_id: int, db: Session = Depends(get_db)
) -> list[ModificationRequestRead]:
    """List the modification requests handled by a guide."""
    if user_service.get_guide(db, guide_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Guide not found")
    return modification_request_service.list_guide_modification_requests(db, guide_id)


@router.post(
    "/itineraries/{itinerary_id}/assignments/{tourist_id}/modification-requests",
    response_model=ModificationRequestRead,
    status_code=status.HTTP_201_CREATED,
)
def create_modification_request(
    itinerary_id: int,
    tourist_id: int,
    data: ModificationRequestCreate,
    user: User = Depends(require_tourist),
    db: Session = Depends(get_db),
) -> ModificationRequestRead:
    """Request a change in an assignment, handled by the travel group guide by default."""
    forbid_acting_for_others(user, tourist_id)
    _ensure_assignment_exists(db, itinerary_id, tourist_id, data.assignment_date)
    guide_id = data.guide_id
    if guide_id is None:
        guide_id = modification_request_service.default_guide_id(db, tourist_id)
        if guide_id is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Tourist has no single travel group guide; guide_id is required",
            )
    elif user_service.get_guide(db, guide_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Guide not found")
    if (
        modification_request_service.get_modification_request(
            db, itinerary_id, tourist_id, data.assignment_date, guide_id, data.request_date
        ) 
        is not None
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Modification request already exists",
        )
    return modification_request_service.create_modification_request(
        db, itinerary_id, tourist_id, guide_id, data
    )


@router.patch(
    "/itineraries/{itinerary_id}/assignments/{tourist_id}/{assignment_date}"
    "/modification-requests/{guide_id}/{request_date}",
    response_model=ModificationRequestRead,
)
def update_modification_request(
    itinerary_id: int,
    tourist_id: int,
    assignment_date: date,
    guide_id: int,
    request_date: datetime,
    data: ModificationRequestUpdate,
    user: User = Depends(require_guide),
    db: Session = Depends(get_db),
) -> ModificationRequestRead:
    """Update a modification request, typically to advance its status and record its result."""
    forbid_acting_for_others(user, guide_id)
    modification_request = _get_modification_request_or_404(
        db, itinerary_id, tourist_id, assignment_date, guide_id, request_date
    )
    return modification_request_service.update_modification_request(db, modification_request, data)


@router.delete(
    "/itineraries/{itinerary_id}/assignments/{tourist_id}/{assignment_date}/modification-requests/{guide_id}/{request_date}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_modification_request(
    itinerary_id: int,
    tourist_id: int,
    assignment_date: date,
    guide_id: int,
    request_date: datetime,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    """Delete a modification request; only the tourist that made it or an admin can."""
    forbid_acting_for_others(user, tourist_id)
    modification_request = _get_modification_request_or_404(
        db, itinerary_id, tourist_id, assignment_date, guide_id, request_date
    )
    modification_request_service.delete_modification_request(db, modification_request)
