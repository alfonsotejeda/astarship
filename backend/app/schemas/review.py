"""Review history schemas."""

from datetime import date

from pydantic import BaseModel

from app.models.status import ItineraryStatus


class ItineraryReview(BaseModel):
    """A validation or approval made by the current reviewer."""

    itinerary_id: int
    package_name: str
    guide_name: str
    review_date: date
    result: ItineraryStatus
    observations: str | None
