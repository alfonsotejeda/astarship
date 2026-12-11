"""Assignment schema."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.models.status import AssignmentStatus
from app.schemas.base import ORMSchema


class AssignmentCreate(BaseModel):
    """Fields required to assign an itinerary to a tourist; it is always born assigned."""

    admin_id: int
    assignment_date: date = Field(default_factory=date.today)


class AssignmentAssign(BaseModel):
    """Payload of POST /itineraries/{itinerary_id}/assignments: assign it to several tourists.

    ``start_date`` is the first day of the trip, stored as the assignment date: the
    tourist's "today" screen and trip dates count from it. It defaults to today.
    """

    user_ids: list[int] = Field(min_length=1)
    start_date: date = Field(default_factory=date.today)


class AssignmentAssigned(BaseModel):
    """Tourists an itinerary was assigned to in one call."""

    itinerary_id: int
    user_ids: list[int]


class AssignmentUpdate(BaseModel):
    """Fields allowed when updating an assignment."""

    status: AssignmentStatus | None = None


class AssignmentRead(ORMSchema):
    """Assignment fields returned by the API."""

    itinerary_id: int
    tourist_id: int
    assignment_date: date
    status: AssignmentStatus
    admin_id: int

class AssignmentBulkCreate(BaseModel):
    """Tourists to assign to an itinerary: either an explicit list or a whole travel group."""

    tourist_ids: list[int] | None = Field(default=None, min_length=1)
    travel_group_id: int | None = None
    assignment_date: date = Field(default_factory=date.today)

    @model_validator(mode="after")
    def exactly_one_target(self) -> "AssignmentBulkCreate":
        """Require tourist_ids or travel_group_id, but not both."""
        if (self.tourist_ids is None) == (self.travel_group_id is None):
                raise ValueError("Provide either tourist_ids or travel_group_id, not both")
        return self

class AssignmentRejection(BaseModel):
    """A tourist that could not be assigned, with the rule that stopped it."""
    tourist_id: int
    reason: Literal["already_assigned_in_package", "not_booked_in_package"]

class AssignmentBulkRead(BaseModel):
    """Result of a bulk assignment: who was assigned and who was rejected."""
    assigned: list[AssignmentRead]
    rejected: list[AssignmentRejection]