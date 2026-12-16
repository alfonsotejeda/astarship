"""Activity routes."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps.auth import get_current_user, require_admin, require_guide
from app.db.session import get_db
from app.models.status import ReviewStatus
from app.models.user.user import User
from app.schemas.activity import (
    ActivityCreate,
    ActivityCreateResponse,
    ActivityMerge,
    ActivityRead,
    ActivityUpdate,
    DuplicatePair,
    DuplicateWarning,
)
from app.services import activity as activity_service

router = APIRouter(prefix="/activities", tags=["activities"])


def _get_activity_or_404(db: Session, activity_id: int):
    """Return the activity or raise a 404."""
    activity = activity_service.get_activity(db, activity_id)
    if activity is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Activity not found")
    return activity


@router.get("", response_model=list[ActivityRead])
def list_activities(
    status: ReviewStatus | None = None,
    db: Session = Depends(get_db),
    viewer: User = Depends(get_current_user),
) -> list[ActivityRead]:
    """List the activities the user can see, optionally filtered by status (RNF-10)."""
    return activity_service.list_activities(db, viewer, status)


@router.get("/duplicates",
        response_model=list[DuplicatePair],
        dependencies= [Depends(require_admin)],
        )
def list_duplicates(db: Session = Depends(get_db)) -> list[dict]:
    """List the pairs of activities that look duplicated (RF-06)."""
    return [
        {"pair": f"{a.id}-{b.id}", "similarity": round(score, 2), "first": a, "second": b}
        for a, b, score in activity_service.list_duplicate_pairs(db)
    ]

@router.post(
        "/duplicates/{pair}/dismiss",
        status_code= status.HTTP_204_NO_CONTENT,
        dependencies=[Depends(require_admin)],
)
def dismiss_duplicate(pair: str, db: Session = Depends(get_db)) -> None:
    """Discard the warning: the admin decided the two activities are different."""
    try:
        first_id, second_id = (int(part) for part in pair.split("-"))
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail= "The pair must look like '3-7'",
        ) from error
    try:
        activity_service.dismiss_pair(db, first_id, second_id)
    except LookupError as error:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(error)) from error


@router.get("/{activity_id}", response_model=ActivityRead)
def get_activity(
    activity_id: int, db: Session = Depends(get_db), viewer: User = Depends(get_current_user)
) -> ActivityRead:
    """Get a single activity by id; one the user can't see is reported as missing (RNF-10)."""
    activity = activity_service.get_visible_activity(db, activity_id, viewer)
    if activity is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Activity not found")
    return activity


@router.post("", response_model=ActivityCreateResponse, status_code=status.HTTP_201_CREATED)
def create_activity(
    data: ActivityCreate,
    db: Session = Depends(get_db),
    guide: User = Depends(require_guide),
) -> ActivityRead:
    """Create a new activity whose author is the logged-in guide."""
    try:
        activity = activity_service.create_activity(db , data, guide.id)
    except LookupError as error:
        raise HTTPException(status_code= status.HTTP_404_NOT_FOUND, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail = str(error)) from error
    created = ActivityCreateResponse.model_validate(activity)
    created.possible_duplicates = [
        DuplicateWarning.model_validate(similar)
        for similar in activity_service.find_similar(
            db, activity.name, activity.attraction_id, guide, exclude_id=activity.id
        )
    ]
    return created


@router.patch("/{activity_id}", response_model=ActivityRead)
def update_activity(
    activity_id: int,
    data: ActivityUpdate,
    db: Session = Depends(get_db),
    guide: User = Depends(require_guide),
) -> ActivityRead:
    """Update an activity; only the guide who described it can (RN-01)."""
    activity = activity_service.get_visible_activity(db, activity_id, guide)
    if activity is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Activity not found")
    if activity.guide_id != guide.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the guide who described this activity can edit it",
        )
    try:
        return activity_service.update_activity(db, activity, data)
    except LookupError as error:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(error)) from error


@router.delete(
    "/{activity_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(require_admin)]
)
def delete_activity(activity_id: int, db: Session = Depends(get_db)) -> None:
    """Delete an activity."""
    activity = _get_activity_or_404(db, activity_id)
    activity_service.delete_activity(db, activity)


@router.get("/by_type/{activity_type_code}", response_model=list[ActivityRead])
def activities_by_type(
    activity_type_code: str,
    db: Session = Depends(get_db),
    viewer: User = Depends(get_current_user),
) -> list[ActivityRead]:
    """List the activities of a specific type that the user can see."""
    try:
        return activity_service.activities_by_type(db, activity_type_code, viewer)
    except LookupError as error:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(error)) from error


@router.post(
    "/{activity_id}/merge",
    response_model=ActivityRead,
)
def merge_activity(
    activity_id: int,
    data: ActivityMerge,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> ActivityRead:
    """Merge this activity into `into`: its uses move there and this one is deleted."""
    source = _get_activity_or_404(db, activity_id)
    target = _get_activity_or_404(db, data.into)

    try:
        activity_service.merge_activities(db, source, target)
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail= str(error)) from error
    return activity_service.get_visible_activity(db, data.into, admin)