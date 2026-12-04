"""Rating routes for guides (RF-27)."""

from typing import Literal

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps.auth import require_guide
from app.db.session import get_db
from app.models.user.user import User
from app.schemas.rating import ActivityRating
from app.services import rating as rating_service

router = APIRouter(prefix="/ratings", tags=["ratings"])


@router.get("", response_model=list[ActivityRating])
def list_ratings(
    guide: Literal["me"] = "me",
    user: User = Depends(require_guide),
    db: Session = Depends(get_db),
) -> list[ActivityRating]:
    """List the ratings of the activities in the authenticated guide's packages (RNF-10)."""
    return rating_service.list_guide_ratings(db, user.id)
