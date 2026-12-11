"""Package schema."""

from datetime import date
from typing import Literal

from pydantic import BaseModel

from app.models.status import ReviewStatus
from app.schemas.base import ORMSchema
from app.schemas.category import CategoryRead
from app.schemas.package_validation import PackageValidationRead

# What someone may do with a package (MERX v1.8): the admin edits it, the manager validates it
# and its itineraries, and each guide generates or validates itineraries as authorized (RN-02)
PackagePermission = Literal[
    "edit_package", "validate_package", "generate_itinerary", "validate_itinerary"
]


class PackageCreateRequest(BaseModel):
    """What the API receives to create a package; the admin is the one who asks."""

    name: str
    destination: str
    # Picked from the list of cities; the destination then takes the city's name
    city_id: int | None = None


class PackageCreate(PackageCreateRequest):
    """Fields required to create a package.

    A package is always born pending: `status` only changes through an update.
    The admin that generates it is fixed at creation.
    """

    admin_id: int


class PackageUpdate(BaseModel):
    """Fields allowed when updating a package."""

    name: str | None = None
    destination: str | None = None
    city_id: int | None = None
    status: ReviewStatus | None = None


class PackageSummary(ORMSchema):
    """The package's own fields, read straight from the model."""

    id: int
    name: str
    destination: str
    status: ReviewStatus
    creation_date: date
    admin_id: int
    city_id: int | None = None
    categories: list[CategoryRead]


class PackagePerson(BaseModel):
    """Someone with at least one permission on the package."""

    user_id: int
    name: str
    permissions: list[PackagePermission]


class PackageRead(PackageSummary):
    """A package as the Paquetes screen shows it to the user who asks.

    Only `package_service.read_packages` builds it: every field is required, so a field it
    forgets fails there, in the tests, instead of reaching the API half filled.
    """

    admin_name: str
    approved_itineraries: int
    total_itineraries: int
    enrolled: int
    people: list[PackagePerson]
    my_permissions: list[PackagePermission]
    can_edit: bool
    can_validate: bool
    last_validation: PackageValidationRead | None


class PackageCategoriesUpdate(BaseModel):
    """Categories a package must cover; they replace the current ones."""

    category_ids: list[int]
