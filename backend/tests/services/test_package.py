"""Tests for the package service."""

from datetime import date

import pytest
from sqlalchemy import event

from app.models.booking import Booking
from app.models.status import BookingStatus, ItineraryStatus, ReviewStatus
from app.schemas.authorization import AuthorizationUpsert
from app.schemas.category import CategoryCreate
from app.schemas.itinerary import ItineraryCreate
from app.schemas.package import PackageCategoriesUpdate, PackageCreate, PackageUpdate
from app.schemas.user import AdminCreate, GuideCreate, TouristCreate
from app.services import authorization as authorization_service
from app.services import category as category_service
from app.services import itinerary as itinerary_service
from app.services import package as package_service
from app.services import user as user_service


@pytest.fixture
def admin_id(db_session):
    """Id of an admin that generates the packages of a test."""
    return user_service.create_user(
        db_session, AdminCreate(name="Ada", role="admin", email="ada@example.com", password="x")
    ).id


def _create_package(db_session, admin_id, name="Europa Capitales", destination="París"):
    """Create a helper package with sensible defaults."""
    return package_service.create_package(
        db_session, PackageCreate(name=name, destination=destination, admin_id=admin_id)
    )


def test_create_package_persists_as_pending(db_session, admin_id):
    package = _create_package(db_session, admin_id)

    assert package.id is not None
    assert package.name == "Europa Capitales"
    assert package.destination == "París"
    assert package.status is ReviewStatus.PENDING
    assert package.creation_date is not None
    assert package.admin_id == admin_id
    assert package.admin.packages == [package]


def test_get_package_returns_none_when_missing(db_session):
    assert package_service.get_package(db_session, 999) is None


def test_create_package_rejects_duplicate_name_destination(db_session, admin_id):
    _create_package(db_session, admin_id)

    with pytest.raises(ValueError, match="already exists"):
        package_service.create_package(
            db_session,
            PackageCreate(name="Europa Capitales", destination="París", admin_id=admin_id),
        )


def test_create_package_allows_same_name_with_other_destination(db_session, admin_id):
    _create_package(db_session, admin_id)

    package = package_service.create_package(
        db_session, PackageCreate(name="Europa Capitales", destination="Roma", admin_id=admin_id)
    )

    assert package.destination == "Roma"


def test_update_package_applies_partial_changes(db_session, admin_id):
    package = _create_package(db_session, admin_id)

    updated = package_service.update_package(
        db_session, package, PackageUpdate(status=ReviewStatus.APPROVED)
    )

    assert updated.status is ReviewStatus.APPROVED
    assert updated.name == "Europa Capitales"


def test_update_package_rejects_collision_with_other_package(db_session, admin_id):
    _create_package(db_session, admin_id, name="Otro", destination="Roma")
    package = _create_package(db_session, admin_id)

    with pytest.raises(ValueError, match="already exists"):
        package_service.update_package(
            db_session, package, PackageUpdate(name="Otro", destination="Roma")
        )


def test_update_package_allows_keeping_its_own_values(db_session, admin_id):
    package = _create_package(db_session, admin_id)

    updated = package_service.update_package(
        db_session,
        package,
        PackageUpdate(name="Europa Capitales", destination="París"),
    )

    assert updated.name == "Europa Capitales"


def test_delete_package_removes_it(db_session, admin_id):
    package = _create_package(db_session, admin_id)

    package_service.delete_package(db_session, package)

    assert package_service.get_package(db_session, package.id) is None


def test_list_packages_filters_by_status(db_session, admin_id, admin_viewer):
    approved = _create_package(db_session, admin_id, name="A", destination="Roma")
    _create_package(db_session, admin_id, name="B", destination="Roma")
    package_service.update_package(
        db_session, approved, PackageUpdate(status=ReviewStatus.APPROVED)
    )

    result = package_service.list_packages(db_session, admin_viewer, ReviewStatus.APPROVED)

    assert [p.id for p in result] == [approved.id]


@pytest.fixture
def category_ids(db_session):
    """Ids of three stored categories, in creation order."""
    return [
        category_service.create_category(db_session, CategoryCreate(name=name)).id
        for name in ("Cultura", "Gastronomia", "Aventura")
    ]


def _set_categories(db_session, package, ids):
    return package_service.set_package_categories(
        db_session, package, PackageCategoriesUpdate(category_ids=ids)
    )


def _category_ids(package):
    return {category.id for category in package.categories}


def _approve(db_session, package):
    package_service.update_package(db_session, package, PackageUpdate(status=ReviewStatus.APPROVED))


def test_set_package_categories_stores_them(db_session, admin_id, category_ids):
    package = _create_package(db_session, admin_id)

    updated = _set_categories(db_session, package, category_ids[:2])

    assert _category_ids(updated) == set(category_ids[:2])


def test_set_package_categories_replaces_the_previous_ones(db_session, admin_id, category_ids):
    package = _create_package(db_session, admin_id)
    _set_categories(db_session, package, category_ids[:2])

    updated = _set_categories(db_session, package, category_ids[1:])

    assert _category_ids(updated) == set(category_ids[1:])


def test_set_package_categories_with_empty_list_removes_them(db_session, admin_id, category_ids):
    package = _create_package(db_session, admin_id)
    _set_categories(db_session, package, category_ids)

    updated = _set_categories(db_session, package, [])

    assert updated.categories == []


def test_set_package_categories_ignores_order_and_repeats(db_session, admin_id, category_ids):
    first, second, _ = category_ids
    package = _create_package(db_session, admin_id)
    _set_categories(db_session, package, [first, second])
    _approve(db_session, package)

    updated = _set_categories(db_session, package, [second, first, first])

    assert _category_ids(updated) == {first, second}
    assert updated.status is ReviewStatus.APPROVED


def test_set_package_categories_sends_approved_package_back_to_pending(
    db_session, admin_id, category_ids
):
    package = _create_package(db_session, admin_id)
    _set_categories(db_session, package, category_ids[:1])
    _approve(db_session, package)

    updated = _set_categories(db_session, package, category_ids[:2])

    assert updated.status is ReviewStatus.PENDING


@pytest.mark.parametrize("status", [ReviewStatus.PENDING, ReviewStatus.REJECTED])
def test_set_package_categories_keeps_status_when_not_approved(
    db_session, admin_id, category_ids, status
):
    package = _create_package(db_session, admin_id)
    package_service.update_package(db_session, package, PackageUpdate(status=status))

    updated = _set_categories(db_session, package, category_ids)

    assert updated.status is status


def test_set_package_categories_with_unknown_category_raises_and_changes_nothing(
    db_session, admin_id, category_ids
):
    package = _create_package(db_session, admin_id)
    _set_categories(db_session, package, category_ids[:1])
    _approve(db_session, package)

    with pytest.raises(LookupError, match=r"Categories not found: \[998, 999\]"):
        _set_categories(db_session, package, [category_ids[0], 999, 998])

    db_session.refresh(package)
    assert _category_ids(package) == set(category_ids[:1])
    assert package.status is ReviewStatus.APPROVED


@pytest.fixture
def insert_package(db_session, admin_id, category_ids):
    """Create a package covered by two categories and return it."""

    def insert(name="Europa Capitales", destination="París"):
        package = package_service.create_package(
            db_session,
            PackageCreate(name=name, destination=destination, admin_id=admin_id),
        )
        package_service.set_package_categories(
            db_session,
            package,
            PackageCategoriesUpdate(category_ids=category_ids[:2]),
        )
        return package

    return insert


def _read_all(db_session, viewer):
    """List the packages the viewer sees, as the API returns them."""
    return package_service.read_packages(
        db_session, package_service.list_packages(db_session, viewer), viewer
    )


def _queries_to_read_packages(db_session, viewer) -> int:
    """Count the SQL queries of listing the packages as the API returns them."""
    engine = db_session.get_bind()
    queries = []

    def record(*args):
        queries.append(args[2])

    event.listen(engine, "before_cursor_execute", record)
    try:
        db_session.expire_all()  # forget what is loaded, as a new request would
        _read_all(db_session, viewer)
    finally:
        event.remove(engine, "before_cursor_execute", record)
    return len(queries)


def test_listing_packages_takes_the_same_queries_however_many_there_are(
    db_session, insert_package, admin_viewer
):
    insert_package("A", "Roma")
    insert_package("B", "Roma")
    db_session.commit()
    with_two = _queries_to_read_packages(db_session, admin_viewer)

    insert_package("C", "París")
    insert_package("D", "Lisboa")
    db_session.commit()

    assert _queries_to_read_packages(db_session, admin_viewer) == with_two


def _create_guide(db_session, name="Gil", email="gil@example.com"):
    return user_service.create_user(
        db_session,
        GuideCreate(name=name, role="guide", email=email, password="x", specialty="History"),
    )


def _create_itinerary(db_session, package, guide_id, status):
    itinerary = itinerary_service.create_itinerary(
        db_session,
        ItineraryCreate(
            creation_date=date(2026, 1, 1),
            activity_count=2,
            package_id=package.id,
            guide_id=guide_id,
        ),
    )
    itinerary.status = status
    db_session.commit()
    return itinerary


def _create_tourist(db_session, name):
    return user_service.create_user(
        db_session,
        TouristCreate(
            name=name,
            role="tourist",
            email=f"{name.lower()}-trip@example.com",
            password="x",
            age=30,
        ),
    )


def _book(db_session, tourist, package, status):
    reason = "Sin plazas" if status is BookingStatus.REJECTED else None
    db_session.add(
        Booking(
            tourist_id=tourist.id,
            package_id=package.id,
            status=status,
            rejection_reason=reason,
        )
    )
    db_session.commit()


def test_list_packages_counts_total_and_approved_itineraries(db_session, admin_id, admin_viewer):
    package = _create_package(db_session, admin_id, name="Andes", destination="Peru")
    guide = _create_guide(db_session)
    authorization_service.create_authorization(
        db_session, package.id, guide.id, AuthorizationUpsert(can_generate=True)
    )
    _create_itinerary(db_session, package, guide.id, ItineraryStatus.APPROVED)
    _create_itinerary(db_session, package, guide.id, ItineraryStatus.PENDING)
    _create_itinerary(db_session, package, guide.id, ItineraryStatus.REJECTED)
    other = _create_package(db_session, admin_id, name="Alps", destination="Swiss")
    _create_itinerary(db_session, other, guide.id, ItineraryStatus.APPROVED)

    by_id = {p.id: p for p in _read_all(db_session, admin_viewer)}

    assert by_id[package.id].total_itineraries == 3
    assert by_id[package.id].approved_itineraries == 1
    assert by_id[other.id].total_itineraries == 1
    assert by_id[other.id].approved_itineraries == 1


def test_enrolled_counts_pending_and_assigned_bookings(db_session, admin_id, admin_viewer):
    package = _create_package(db_session, admin_id, name="Andes", destination="Peru")
    other = _create_package(db_session, admin_id, name="Alps", destination="Swiss")
    ada, ben, cleo, dan = (_create_tourist(db_session, n) for n in ("Ada", "Ben", "Cleo", "Dan"))
    _book(db_session, ada, package, BookingStatus.PENDING)
    _book(db_session, ben, package, BookingStatus.ASSIGNED)
    _book(db_session, cleo, package, BookingStatus.REJECTED)
    _book(db_session, dan, package, BookingStatus.CANCELLED)
    _book(db_session, ada, other, BookingStatus.PENDING)

    by_id = {p.id: p for p in _read_all(db_session, admin_viewer)}

    # A package with bookings but no itinerary yet still has its enrolled tourists.
    assert by_id[package.id].enrolled == 2
    assert by_id[other.id].enrolled == 1


def test_list_packages_without_itineraries_has_zero_counters(db_session, admin_id, admin_viewer):
    _create_package(db_session, admin_id, name="Vacío", destination="Ningún sitio")

    read = _read_all(db_session, admin_viewer)[0]

    assert read.total_itineraries == 0
    assert read.approved_itineraries == 0
    assert read.enrolled == 0
