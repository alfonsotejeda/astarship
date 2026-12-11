"""Package service."""

from collections import defaultdict
from typing import Literal

from sqlalchemy import Select, and_, case, delete, false, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.models.authorization import Authorization
from app.models.booking import Booking
from app.models.category import Category
from app.models.coverage import Coverage
from app.models.itinerary import Itinerary
from app.models.package import Package
from app.models.package_validation import PackageValidation
from app.models.status import BookingStatus, ItineraryStatus, ReviewStatus
from app.models.user.operations_manager import OperationsManager
from app.models.user.user import User, UserRole
from app.schemas.package import (
    PackageCategoriesUpdate,
    PackageCreate,
    PackagePermission,
    PackagePerson,
    PackageRead,
    PackageSummary,
    PackageUpdate,
)
from app.schemas.package_validation import PackageValidationRead
from app.services import city as city_service

# The manager validates every package and every itinerary (MERX v1.8)
MANAGER_PERMISSIONS: list[PackagePermission] = ["validate_itinerary", "validate_package"]


def list_packages(
    db: Session,
    viewer: User,
    status: ReviewStatus | None = None,
    permission: Literal["generate_itinerary"] | None = None,
) -> list[Package]:
    """Return the packages the viewer may see (RNF-10), optionally filtered.

    With `permission="generate_itinerary"`, only those the viewer can generate itineraries
    for: approved (RN-09) and with the guide authorized to generate (RN-02), the same rules
    the generator checks.

    The categories come in one extra query (selectinload), so listing N packages doesn't
    take N more queries.
    """
    statement = _visible_to(select(Package).options(selectinload(Package.categories)), viewer)
    if status is not None:
        statement = statement.where(Package.status == status)
    if permission == "generate_itinerary":
        statement = statement.where(
            Package.status == ReviewStatus.APPROVED,
            _authorized(viewer.id, Authorization.can_generate.is_(True)),
        )
    return list(db.scalars(statement.order_by(Package.id)))


def get_package(db: Session, package_id: int) -> Package | None:
    """Return a package by id, or None if it doesn't exist; it doesn't look at who asks."""
    return db.get(Package, package_id, options=[selectinload(Package.categories)])


def get_visible_package(db: Session, package_id: int, viewer: User) -> Package | None:
    """Return the package if it exists and the viewer may see it (RNF-10), else None."""
    statement = _visible_to(
        select(Package).options(selectinload(Package.categories)).where(Package.id == package_id),
        viewer,
    )
    return db.scalars(statement).first()


def _visible_to(statement: Select, viewer: User) -> Select:
    """Keep the packages the viewer sees (RNF-10).

    The admin and the manager see every package; a guide, those where they hold a
    permission; anyone else, none (tourists browse the catalog instead).
    """
    role = viewer.role
    if role in (UserRole.ADMIN, UserRole.OPERATIONS_MANAGER):
        return statement
    if role is UserRole.GUIDE:
        flags = or_(Authorization.can_generate.is_(True), Authorization.can_validate.is_(True))
        return statement.where(_authorized(viewer.id, flags))
    return statement.where(false())


def _authorized(guide_id: int, flags):
    """EXISTS an authorization of the guide on the package with the given flags."""
    return (
        select(Authorization.package_id)
        .where(
            Authorization.package_id == Package.id,
            Authorization.guide_id == guide_id,
            flags,
        )
        .exists()
    )


def read_package(db: Session, package: Package, viewer: User) -> PackageRead:
    """Build the response of one package for the viewer."""
    return read_packages(db, [package], viewer)[0]


def read_packages(db: Session, packages: list[Package], viewer: User) -> list[PackageRead]:
    """Build the response of each package as the viewer sees it.

    Everything that isn't a column of the package comes from six queries, whatever the
    number of packages: itinerary counters, enrolled tourists, guide authorizations,
    managers, last validations and admin names.

    - `enrolled`: tourists with a pending or assigned booking (RF-10); a rejected or
      cancelled one doesn't count.
    - `people`: the guides with a permission on the package plus every manager, by user id.
    - `my_permissions`: the viewer's own entry in `people`; the admin has none.
    - `can_edit`: the viewer is the admin. `can_validate`: the viewer is a manager and the
      package is waiting for validation.
    """
    if not packages:
        return []
    ids = [package.id for package in packages]
    itinerary_counts = _itinerary_counts(db, ids)
    enrolled = _enrolled_counts(db, ids)
    guides = _guides_with_permissions(db, ids)
    managers = _managers(db)
    validations = _last_validations(db, ids)
    admin_names = _names(db, {package.admin_id for package in packages})

    role = viewer.role
    reads = []
    for package in packages:
        total, approved = itinerary_counts.get(package.id, (0, 0))
        people = sorted(guides[package.id] + managers, key=lambda person: person.user_id)
        mine = next((person for person in people if person.user_id == viewer.id), None)
        reads.append(
            PackageRead(
                **PackageSummary.model_validate(package).model_dump(),
                admin_name=admin_names[package.admin_id],
                approved_itineraries=approved,
                total_itineraries=total,
                enrolled=enrolled.get(package.id, 0),
                people=people,
                my_permissions=mine.permissions if mine is not None else [],
                can_edit=role is UserRole.ADMIN,
                can_validate=role is UserRole.OPERATIONS_MANAGER
                and package.status == ReviewStatus.PENDING,
                last_validation=validations.get(package.id),
            )
        )
    return reads


def _itinerary_counts(db: Session, ids: list[int]) -> dict[int, tuple[int, int]]:
    """Total and approved itineraries of each package."""
    statement = (
        select(
            Itinerary.package_id,
            func.count(Itinerary.id),
            func.count(case((Itinerary.status == ItineraryStatus.APPROVED, Itinerary.id))),
        )
        .where(Itinerary.package_id.in_(ids))
        .group_by(Itinerary.package_id)
    )
    return {package_id: (total, approved) for package_id, total, approved in db.execute(statement)}


def _enrolled_counts(db: Session, ids: list[int]) -> dict[int, int]:
    """Tourists with a pending or assigned booking in each package."""
    statement = (
        select(Booking.package_id, func.count(Booking.tourist_id))
        .where(
            Booking.package_id.in_(ids),
            Booking.status.in_([BookingStatus.PENDING, BookingStatus.ASSIGNED]),
        )
        .group_by(Booking.package_id)
    )
    return dict(db.execute(statement).all())


def _guides_with_permissions(db: Session, ids: list[int]) -> defaultdict[int, list[PackagePerson]]:
    """The guides authorized on each package, with what they may do (RN-02)."""
    statement = (
        select(
            Authorization.package_id,
            Authorization.guide_id,
            User.name,
            Authorization.can_generate,
            Authorization.can_validate,
        )
        .join(User, User.id == Authorization.guide_id)
        .where(Authorization.package_id.in_(ids))
    )
    people: defaultdict[int, list[PackagePerson]] = defaultdict(list)
    for package_id, guide_id, name, can_generate, can_validate in db.execute(statement):
        permissions: list[PackagePermission] = []
        if can_generate:
            permissions.append("generate_itinerary")
        if can_validate:
            permissions.append("validate_itinerary")
        if permissions:
            people[package_id].append(
                PackagePerson(user_id=guide_id, name=name, permissions=permissions)
            )
    return people


def _managers(db: Session) -> list[PackagePerson]:
    """Every operations manager, who may validate any package and its itineraries."""
    statement = select(OperationsManager.id, User.name).join(User, User.id == OperationsManager.id)
    return [
        PackagePerson(user_id=manager_id, name=name, permissions=MANAGER_PERMISSIONS)
        for manager_id, name in db.execute(statement)
    ]


def _last_validations(db: Session, ids: list[int]) -> dict[int, PackageValidationRead]:
    """The most recent validation of each package, with the manager's name."""
    latest = (
        select(
            PackageValidation.package_id,
            func.max(PackageValidation.validation_date).label("validation_date"),
        )
        .where(PackageValidation.package_id.in_(ids))
        .group_by(PackageValidation.package_id)
        .subquery()
    )
    statement = (
        select(PackageValidation, User.name)
        .join(
            latest,
            and_(
                PackageValidation.package_id == latest.c.package_id,
                PackageValidation.validation_date == latest.c.validation_date,
            ),
        )
        .join(User, User.id == PackageValidation.manager_id)
    )
    return {
        validation.package_id: PackageValidationRead(
            reviewer_id=validation.manager_id,
            reviewer_name=name,
            validation_date=validation.validation_date,
            result=validation.result,
            observations=validation.observations,
        )
        for validation, name in db.execute(statement)
    }


def _names(db: Session, user_ids: set[int]) -> dict[int, str]:
    """The name of each user."""
    return dict(db.execute(select(User.id, User.name).where(User.id.in_(user_ids))).all())


def find_package_by_name_destination(
    db: Session, name: str, destination: str, exclude_id: int | None = None
) -> Package | None:
    """Return a package with the given name and destination, if any.

    Args:
        db: Database session.
        name: Package name to match.
        destination: Package destination to match.
        exclude_id: Package id to ignore, used when updating a package itself.

    Returns:
        The matching package, or None when no other package uses the pair.
    """
    statement = select(Package).where(Package.name == name, Package.destination == destination)
    if exclude_id is not None:
        statement = statement.where(Package.id != exclude_id)
    return db.scalars(statement).first()


def create_package(db: Session, data: PackageCreate) -> Package:
    """Create and persist a new package, always pending on creation.

    Args:
        db: Database session.
        data: Creation payload with name, destination and the generating admin.

    Returns:
        The persisted package.

    Raises:
        LookupError: If the city does not exist.
        ValueError: If another package already uses the same name and destination.
    """
    destination, city_id = _destination(db, data.destination, data.city_id)
    if find_package_by_name_destination(db, data.name, destination) is not None:
        raise ValueError("Package with this name and destination already exists")
    package = Package(
        name=data.name, destination=destination, city_id=city_id, admin_id=data.admin_id
    )
    db.add(package)
    db.commit()
    db.refresh(package)
    return package


def update_package(db: Session, package: Package, data: PackageUpdate) -> Package:
    """Apply partial updates to an existing package.

    Fields sent as `null` are treated as not sent, since no Package column is nullable.

    Args:
        db: Database session.
        package: Package to update.
        data: Payload with only the fields that change.

    Returns:
        The updated package.

    Raises:
        LookupError: If the city does not exist.
        ValueError: If the update collides with another package's name and destination.
    """
    updates = {
        field: value
        for field, value in data.model_dump(exclude_unset=True).items()
        if value is not None
    }
    if "city_id" in updates or "destination" in updates:
        destination = updates.get("destination", package.destination)
        updates["destination"], updates["city_id"] = _destination(
            db, destination, updates.get("city_id")
        )
    name = updates.get("name", package.name)
    destination = updates.get("destination", package.destination)
    clash = find_package_by_name_destination(db, name, destination, exclude_id=package.id)
    if clash is not None:
        raise ValueError("Package with this name and destination already exists")
    for field, value in updates.items():
        setattr(package, field, value)
    db.commit()
    db.refresh(package)
    return package


def _destination(db: Session, destination: str, city_id: int | None) -> tuple[str, int | None]:
    """Return the destination and its city.

    A city picked from the list gives the destination its name. A destination written by hand
    links to the city spelled exactly the same, if there is one; it never creates a city, so a
    typo doesn't end up in the list.

    Raises:
        LookupError: If the city picked does not exist.
    """
    if city_id is not None:
        city = city_service.get_city(db, city_id)
        if city is None:
            raise LookupError("City not found")
        return city.name, city.id
    city = city_service.find_city_by_name(db, destination)
    return destination, city.id if city is not None else None


def set_package_categories(db: Session, package: Package, data: PackageCategoriesUpdate) -> Package:
    """Replace the categories a package covers.

    RN-11: if the categories change and the package was approved, it goes back to pending.

    Args:
        db: Database session.
        package: Package whose categories are replaced.
        data: Ids of every category the package must cover; order and repeats don't matter.

    Returns:
        The package with its new categories.

    Raises:
        LookupError: If any of the categories doesn't exist.
    """
    # Part 2: every requested category must exist
    wanted = set(data.category_ids)
    found = set(db.scalars(select(Category.id).where(Category.id.in_(wanted))))
    missing = wanted - found
    if missing:
        raise LookupError(f"Categories not found: {sorted(missing)}")

    # Part 3: nothing to do if the set of categories is the same
    current = {category.id for category in package.categories}
    if wanted == current:
        return package

    # Part 4: replace the coverage rows and apply RN-11, all in one transaction
    db.execute(delete(Coverage).where(Coverage.package_id == package.id))
    db.add_all(Coverage(package_id=package.id, category_id=category_id) for category_id in wanted)
    if package.status == ReviewStatus.APPROVED:
        package.status = ReviewStatus.PENDING
    db.commit()
    db.refresh(package)
    return package


def delete_package(db: Session, package: Package) -> None:
    """Delete a package."""
    db.delete(package)
    db.commit()
