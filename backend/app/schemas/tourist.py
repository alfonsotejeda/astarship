"""Tourist schemas."""

from app.schemas.base import ORMSchema


class EnrolledPackage(ORMSchema):
    """A package a tourist is enrolled in."""

    id: int
    name: str


class GroupTouristRead(ORMSchema):
    """A tourist of a travel group with their packages and assigned itinerary."""

    id: int
    name: str
    email: str
    age: int
    packages: list[EnrolledPackage]
    itinerary_id: int | None = None
