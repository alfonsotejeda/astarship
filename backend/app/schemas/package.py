"""Package schema."""

from datetime import date

from pydantic import BaseModel

from app.models.status import ReviewStatus
from app.schemas.base import ORMSchema
from app.schemas.category import CategoryRead


class PackageCreate(BaseModel):
    """Fields required to create a package.

    A package is always born pending: `status` only changes through an update.
    The admin that generates it is fixed at creation.
    """

    name: str
    destination: str
    admin_id: int


class PackageUpdate(BaseModel):
    """Fields allowed when updating a package."""

    name: str | None = None
    destination: str | None = None
    status: ReviewStatus | None = None


class PackageRead(ORMSchema):
    """Package fields returned by the API."""

    id: int
    name: str
    destination: str
    status: ReviewStatus
    creation_date: date
    admin_id: int
    categories: list[CategoryRead]
    approved_itineraries: int
    total_itineraries: int
    enrolled: int


class PackageCategoriesUpdate(BaseModel):
    """Categories a package must cover; they replace the current ones."""

    category_ids: list[int]
