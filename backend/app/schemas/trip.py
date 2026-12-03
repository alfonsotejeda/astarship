"""Schemas for a tourist's assignments and trips."""

from datetime import date
from typing import Literal, Self

from pydantic import BaseModel, Field, model_validator

from app.models.status import AssignmentStatus
from app.schemas.today import TodayDayRead


class TripEffortRead(BaseModel):
    """Number of activities of each effort band in the itinerary."""

    low: int
    medium: int
    high: int


class TripAssignmentRead(BaseModel):
    """Summary of a trip assigned to the authenticated tourist."""

    itinerary_id: int
    package_name: str
    guide_name: str
    status: AssignmentStatus
    start_date: date
    end_date: date
    days: int
    activity_count: int
    effort: TripEffortRead
    rating: int | None


class TripAssignmentDetail(TripAssignmentRead):
    """Trip detail with every scheduled day and the tourist's visit state."""

    comment: str | None
    trip_days: list[TodayDayRead]


class SupportGuideRead(BaseModel):
    """Another guide of the package that can support a modification request (RF-30)."""

    id: int
    name: str
    specialty: str | None


class TripVisitUpdate(BaseModel):
    """Mark an activity as done or skipped, or send null to leave it pending again."""

    status: Literal["done", "skipped"] | None
    rating: int | None = Field(default=None, ge=1, le=5)


class TripRatingUpdate(BaseModel):
    """Rate the trip once it has finished (RF-26)."""

    rating: int = Field(ge=1, le=5)
    comment: str | None = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def normalize_comment(self) -> Self:
        """Store an empty comment as null."""
        if self.comment is not None:
            self.comment = self.comment.strip() or None
        return self
