"""Assignment schema."""

from datetime import date

from pydantic import BaseModel, Field

from app.models.status import AssignmentStatus
from app.schemas.base import ORMSchema


class AssignmentCreate(BaseModel):
    """Fields required to assign an itinerary to a tourist; it is always born assigned."""

    admin_id: int
    assignment_date: date | None = None


class AssignmentAssign(BaseModel):
    """Payload of POST /itineraries/{itinerary_id}/assignments: assign it to several tourists.

    The frontend also sends ``start_date``; the assignment model has no column
    for it yet, so it is ignored here until a migration adds it.
    """

    model_config = {"extra": "ignore"}

    user_ids: list[int] = Field(min_length=1)


class AssignmentAssigned(BaseModel):
    """Tourists an itinerary was assigned to in one call."""

    itinerary_id: int
    user_ids: list[int]


class AssignmentUpdate(BaseModel):
    """Fields allowed when updating an assignment."""

    assignment_date: date | None = None
    status: AssignmentStatus | None = None


class AssignmentRead(ORMSchema):
    """Assignment fields returned by the API."""

    itinerary_id: int
    tourist_id: int
    assignment_date: date
    status: AssignmentStatus
    admin_id: int
