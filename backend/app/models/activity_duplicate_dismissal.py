"""ActivityDuplicateDismissal model."""

from datetime import UTC, datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


def _utcnow() -> datetime:
    """Return current moment as a timezone-aware UTC timestamp."""
    return datetime.now(UTC)

class ActivityDuplicateDismissal(Base):
    """A pair of activities an admin decided are not duplicates (RN - 03)."""

    __tablename__ = "activity_duplicate_dismissals"
    __table_args__ = (
        CheckConstraint("first_activity_id < second_activity_id", name = "ordered_pair"),
    )

    first_activity_id: Mapped[int] = mapped_column(
        ForeignKey("activities.id", ondelete="CASCADE"), primary_key = True
        )
    second_activity_id: Mapped[int] = mapped_column(
        ForeignKey("activities.id", ondelete="CASCADE"), primary_key= True
    )
    dismissed_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), default= _utcnow)

