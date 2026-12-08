"""Itinerary_validation schema."""

from datetime import datetime
from enum import StrEnum
from typing import Self

from pydantic import BaseModel, field_validator, model_validator

from app.schemas.base import ORMSchema


class ReviewDecision(StrEnum):
    """What a reviewer decides on an itinerary; asking for another one rejects this one."""

    APPROVE = "approve"
    REJECT = "reject"
    REDO = "redo"


class ItineraryReviewCreate(BaseModel):
    """A review sent by the itinerary screen; the reviewer is the authenticated user."""

    result: ReviewDecision
    observations: str | None = None

    @field_validator("observations")
    @classmethod
    def strip_observations(cls, value: str | None) -> str | None:
        """Trim the observations and store an empty text as None."""
        if value is None:
            return None
        return value.strip() or None

    @model_validator(mode="after")
    def require_observations_unless_approved(self) -> Self:
        """Rejecting or asking for another itinerary must explain why."""
        if self.result is not ReviewDecision.APPROVE and self.observations is None:
            raise ValueError("observations are required to reject or ask for another itinerary")
        return self


class ItineraryValidationCreate(BaseModel):
    """Data needed to validate an itinerary."""

    guide_id: int
    result: bool
    observations: str | None = None


class ItineraryValidationRead(ORMSchema):
    """Itinerary validation as returned by the API."""

    itinerary_id: int
    guide_id: int
    validation_date: datetime
    result: bool
    observations: str | None = None
