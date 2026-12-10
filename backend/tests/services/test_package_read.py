"""Tests for what the Paquetes screen gets: visibility (RNF-10) and the fields per viewer."""

from datetime import UTC, datetime

import pytest
from sqlalchemy import event

from app.models.authorization import Authorization
from app.models.package import Package
from app.models.package_validation import PackageValidation
from app.models.status import ReviewStatus, ValidationResult
from app.schemas.user import AdminCreate, GuideCreate, OperationsManagerCreate, TouristCreate
from app.services import package as package_service
from app.services import user as user_service

MANAGER = ["validate_itinerary", "validate_package"]


def _user(db_session, schema, name, **fields):
    return user_service.create_user(
        db_session,
        schema(name=name, email=f"{name.lower()}@example.com", password="x", **fields),
    )


@pytest.fixture
def world(db_session):
    """Three packages, a manager, four guides with different permissions and a tourist.

    - Gil generates and validates in La Habana; Rosa only validates there.
    - Tom generates in Viñales, which is still pending.
    - Nadia has an authorization in La Habana with no permission at all.
    """
    admin = _user(db_session, AdminCreate, "Ana", role="admin")
    manager = _user(db_session, OperationsManagerCreate, "Mia", role="operations_manager")
    gil, rosa, tom, nadia = (
        _user(db_session, GuideCreate, name, role="guide", specialty="Historia")
        for name in ("Gil", "Rosa", "Tom", "Nadia")
    )
    tourist = _user(db_session, TouristCreate, "Teo", role="tourist", age=30)

    def package(name, status):
        new = Package(name=name, destination=name, admin_id=admin.id, status=status)
        db_session.add(new)
        db_session.flush()
        return new

    havana = package("Habana", ReviewStatus.APPROVED)
    vinales = package("Viñales", ReviewStatus.PENDING)
    trinidad = package("Trinidad", ReviewStatus.REJECTED)
    db_session.add_all(
        [
            Authorization(
                guide_id=gil.id, package_id=havana.id, can_generate=True, can_validate=True
            ),
            Authorization(guide_id=rosa.id, package_id=havana.id, can_validate=True),
            Authorization(guide_id=tom.id, package_id=vinales.id, can_generate=True),
            Authorization(guide_id=nadia.id, package_id=havana.id),
            # La Habana was sent back once and then approved: the last one is the approval
            PackageValidation(
                package_id=havana.id,
                manager_id=manager.id,
                validation_date=datetime(2026, 11, 1, 10, tzinfo=UTC),
                result=ValidationResult.REJECTED,
                observations="Falta Gastronomía.",
            ),
            PackageValidation(
                package_id=havana.id,
                manager_id=manager.id,
                validation_date=datetime(2026, 11, 5, 10, tzinfo=UTC),
                result=ValidationResult.APPROVED,
            ),
            PackageValidation(
                package_id=trinidad.id,
                manager_id=manager.id,
                validation_date=datetime(2026, 11, 3, 10, tzinfo=UTC),
                result=ValidationResult.REJECTED,
                observations="Un día no alcanza.",
            ),
        ]
    )
    db_session.commit()
    return {
        "admin": admin,
        "manager": manager,
        "gil": gil,
        "rosa": rosa,
        "tom": tom,
        "nadia": nadia,
        "tourist": tourist,
        "havana": havana,
        "vinales": vinales,
        "trinidad": trinidad,
    }


def _read(db_session, viewer, **filters):
    """The packages the viewer gets from the list, by name."""
    packages = package_service.list_packages(db_session, viewer, **filters)
    return {read.name: read for read in package_service.read_packages(db_session, packages, viewer)}


# --- RNF-10: who sees which packages ----------------------------------------------------


@pytest.mark.parametrize(
    ("who", "expected"),
    [
        ("admin", {"Habana", "Viñales", "Trinidad"}),
        ("manager", {"Habana", "Viñales", "Trinidad"}),
        ("gil", {"Habana"}),
        ("tom", {"Viñales"}),
        ("nadia", set()),  # an authorization with no permission isn't enough
        ("tourist", set()),
    ],
)
def test_each_role_sees_its_packages(db_session, world, who, expected):
    assert set(_read(db_session, world[who])) == expected


def test_a_package_the_guide_cant_see_is_not_found(db_session, world):
    gil = world["gil"]

    assert package_service.get_visible_package(db_session, world["vinales"].id, gil) is None
    assert package_service.get_visible_package(db_session, world["havana"].id, gil) is not None


@pytest.mark.parametrize(
    ("who", "expected"),
    [
        ("gil", {"Habana"}),
        ("rosa", set()),  # only validates
        ("tom", set()),  # Viñales is not approved yet (RN-09)
        ("admin", set()),  # only guides generate
    ],
)
def test_generate_permission_keeps_approved_packages_the_guide_can_generate(
    db_session, world, who, expected
):
    reads = _read(db_session, world[who], permission="generate_itinerary")

    assert set(reads) == expected


# --- The fields of each package -------------------------------------------------------


def test_admin_name_is_the_name_of_the_admin(db_session, world):
    assert _read(db_session, world["admin"])["Habana"].admin_name == "Ana"


def test_people_are_the_guides_with_a_permission_and_every_manager(db_session, world):
    people = _read(db_session, world["admin"])["Habana"].people

    assert [(p.name, p.permissions) for p in people] == [
        ("Mia", MANAGER),
        ("Gil", ["generate_itinerary", "validate_itinerary"]),
        ("Rosa", ["validate_itinerary"]),
    ]


def test_the_admin_edits_and_holds_no_permission(db_session, world):
    havana = _read(db_session, world["admin"])["Habana"]

    assert havana.my_permissions == []
    assert havana.can_edit is True
    assert havana.can_validate is False


def test_the_manager_validates_only_pending_packages(db_session, world):
    reads = _read(db_session, world["manager"])

    assert reads["Viñales"].can_validate is True
    assert reads["Habana"].can_validate is False
    assert reads["Habana"].my_permissions == MANAGER
    assert reads["Habana"].can_edit is False


def test_a_guide_gets_its_own_permissions(db_session, world):
    havana = _read(db_session, world["gil"])["Habana"]

    assert havana.my_permissions == ["generate_itinerary", "validate_itinerary"]
    assert havana.can_edit is False
    assert havana.can_validate is False


def test_last_validation_is_the_most_recent_one(db_session, world):
    reads = _read(db_session, world["admin"])

    havana = reads["Habana"].last_validation
    assert havana is not None
    assert havana.result == ValidationResult.APPROVED
    assert havana.reviewer_name == "Mia"
    assert reads["Trinidad"].last_validation.observations == "Un día no alcanza."
    assert reads["Viñales"].last_validation is None


# --- No N+1 ---------------------------------------------------------------------------


def _queries(db_session, viewer) -> int:
    engine = db_session.get_bind()
    queries = []

    def record(*args):
        queries.append(args[2])

    event.listen(engine, "before_cursor_execute", record)
    try:
        db_session.expire_all()  # forget what is loaded, as a new request would
        _read(db_session, viewer)
    finally:
        event.remove(engine, "before_cursor_execute", record)
    return len(queries)


@pytest.mark.parametrize("who", ["admin", "gil"])
def test_reading_takes_the_same_queries_however_many_packages(db_session, world, who):
    viewer = world[who]
    before = _queries(db_session, viewer)

    for name in ("Cienfuegos", "Baracoa", "Varadero"):
        package = Package(name=name, destination=name, admin_id=world["admin"].id)
        db_session.add(package)
        db_session.flush()
        db_session.add(
            Authorization(guide_id=world["gil"].id, package_id=package.id, can_validate=True)
        )
    db_session.commit()

    assert len(_read(db_session, viewer)) > 1
    assert _queries(db_session, viewer) == before
