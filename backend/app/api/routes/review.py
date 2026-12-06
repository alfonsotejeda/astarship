"""Review history routes."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps.auth import get_current_user
from app.db.session import get_db
from app.models.user.user import User
from app.schemas.review import ItineraryReview
from app.services import review as review_service

router = APIRouter(prefix="/reviews", tags=["reviews"])


@router.get("", response_model=list[ItineraryReview])
def list_my_reviews(
    reviewer: str = "me",
    days: int = Query(default=3650, ge=1, le=3650),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ItineraryReview]:
    """List the current reviewer's validations and approvals of the last `days` days."""
    if reviewer != "me":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only your own reviews are available",
        )
    return review_service.list_reviews_by_reviewer(db, user.id, days)
