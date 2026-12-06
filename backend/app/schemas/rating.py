"""Schemas for the ratings consulted by guides and tourists (RF-27/RF-28)."""

from datetime import date

from pydantic import BaseModel

from app.models.status import AssignmentStatus


class ActivityRating(BaseModel):
    """One rated visit to an activity of a package the guide works on."""

    id: str
    visit_date: date
    tourist_name: str
    package_id: int
    package_name: str
    itinerary_id: int
    activity_id: int
    activity_name: str
    effort_level: int
    rating: int
    comment: str | None
    is_mine: bool


class MyActivityRating(BaseModel):
    """A rating the tourist gave to one activity of a trip."""

    activity_id: int
    activity_name: str
    effort_level: int
    rating: int
    comment: str | None


class TripRatings(BaseModel):
    """The tourist's ratings of one trip, with its overall mean once it has ended."""

    itinerary_id: int
    package_name: str
    status: AssignmentStatus
    start_date: date
    end_date: date
    overall: float | None
    activities: list[MyActivityRating]
