"""Catalog schemas for the tourist-facing package catalogue (RN-09)."""

from datetime import date, time

from pydantic import BaseModel

from app.schemas.attraction import AttractionRead
from app.schemas.category import CategoryRead


class EffortCounts(BaseModel):
    """Number of activities of each effort band in an itinerary."""

    low: int
    medium: int
    high: int


class CatalogStop(BaseModel):
    """An activity as it appears inside a catalogue itinerary day."""

    activity_id: int
    order: int
    start_time: time
    activity_name: str
    attraction_id: int | None
    attraction_name: str | None
    activity_type_code: str | None
    effort_level: int
    duration_minutes: int


class CatalogDay(BaseModel):
    """One day of a catalogue itinerary with its ordered stops."""

    day: int
    date: date
    stops: list[CatalogStop]


class CatalogItinerary(BaseModel):
    """Approved itinerary shown to tourists inside a catalogue package."""

    id: int
    guide_name: str
    activity_count: int
    effort: EffortCounts
    rating: float | None
    days: list[CatalogDay]


class CatalogPackage(BaseModel):
    """Package offered in the tourist catalogue."""

    id: int
    name: str
    destination: str
    categories: list[CategoryRead]
    itinerary_count: int
    min_days: int
    max_days: int
    attraction_count: int
    rating: float | None


class CatalogPackageDetail(CatalogPackage):
    """Catalogue package with its approved itineraries and attractions."""

    itineraries: list[CatalogItinerary]
    attractions: list[AttractionRead]
