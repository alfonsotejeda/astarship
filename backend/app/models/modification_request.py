"""ModificationRequest model."""

from datetime import date, datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    Column,
    ForeignKey,
    ForeignKeyConstraint,
    Table,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.status import ModificationRequestStatus, status_enum

if TYPE_CHECKING:
    from app.models.activity import Activity


# The activities the tourist asked to change; they stay recorded with the request (RF-29).
modification_request_activities = Table(
    "modification_request_activities",
    Base.metadata,
    Column(
        "modification_request_id",
        ForeignKey("modification_requests.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "activity_id",
        ForeignKey("activities.id", ondelete="CASCADE"),
        primary_key=True,
    ),
)


class ModificationRequest(Base):
    """A change a tourist asks for in an assigned itinerary, handled by a guide."""

    __tablename__ = "modification_requests"
    __table_args__ = (
        ForeignKeyConstraint(
            ["itinerary_id", "tourist_id", "assignment_date"],
            ["assignments.itinerary_id", "assignments.tourist_id", "assignments.assignment_date"],
            ondelete="CASCADE",
        ),
        # The legacy nested routes still identify a request by this natural key.
        UniqueConstraint(
            "itinerary_id",
            "tourist_id",
            "assignment_date",
            "guide_id",
            "request_date",
            name="uq_modification_requests_assignment_handler_date",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    itinerary_id: Mapped[int]
    tourist_id: Mapped[int]
    assignment_date: Mapped[date]
    guide_id: Mapped[int] = mapped_column(ForeignKey("guides.id", ondelete="CASCADE"))
    request_date: Mapped[datetime] = mapped_column(default=datetime.now)
    description: Mapped[str] = mapped_column(Text)

    status: Mapped[ModificationRequestStatus] = mapped_column(
        status_enum(ModificationRequestStatus), default=ModificationRequestStatus.REQUESTED
    )

    result: Mapped[str | None] = mapped_column(Text)
    # The extra guide the tourist asked for (RF-30); the assigned one stays in guide_id.
    support_guide_id: Mapped[int | None] = mapped_column(
        ForeignKey("guides.id", ondelete="SET NULL"), nullable=True
    )
    # The itinerary that replaced the assigned one (RF-31); the assignment records the change.
    new_itinerary_id: Mapped[int | None] = mapped_column(nullable=True)

    activities: Mapped[list["Activity"]] = relationship(
        secondary=modification_request_activities,
        order_by="Activity.id",
    )
