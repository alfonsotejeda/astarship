"""Tests for the Package schemas."""

from datetime import date

import pytest
from pydantic import ValidationError

from app.models.status import ReviewStatus
from app.schemas.package import (
    PackageCategoriesUpdate,
    PackageCreate,
    PackageRead,
    PackageUpdate,
)


def test_create_requires_name_destination_admin_id():
    with pytest.raises(ValidationError):
        PackageCreate()
    with pytest.raises(ValidationError):
        PackageCreate(name="X")
    with pytest.raises(ValidationError):
        PackageCreate(name="X", destination="Y")
    with pytest.raises(ValidationError):
        PackageCreate(destination="Y", admin_id=1)


def test_create_accepts_valid_data():
    pkg = PackageCreate(name="Europa Capitales", destination="París", admin_id=1)

    assert pkg.name == "Europa Capitales"
    assert pkg.destination == "París"
    assert pkg.admin_id == 1


def test_update_allows_partial_fields():
    update = PackageUpdate(name="Nuevo nombre")

    assert update.name == "Nuevo nombre"
    assert update.destination is None
    assert update.status is None


def test_update_allows_all_fields():
    update = PackageUpdate(
        name="Nuevo",
        destination="Otro",
        status=ReviewStatus.APPROVED,
    )

    assert update.name == "Nuevo"
    assert update.destination == "Otro"
    assert update.status is ReviewStatus.APPROVED


def test_update_empty_is_valid():
    update = PackageUpdate()

    assert update.model_dump(exclude_unset=True) == {}


def test_categories_update_requires_category_ids():
    with pytest.raises(ValidationError):
        PackageCategoriesUpdate()

    cu = PackageCategoriesUpdate(category_ids=[1, 2])
    assert cu.category_ids == [1, 2]


def test_read_validates_from_orm_instance():
    class FakeORM:
        id = 1
        name = "Europa"
        destination = "París"
        status = ReviewStatus.PENDING
        creation_date = date(2026, 1, 1)
        admin_id = 1
        categories = []
        approved_itineraries = 0
        total_itineraries = 1
        enrolled = 0
        admin_name = "Ana"
        people = []
        my_permissions = []
        can_edit = True
        can_validate = False
        last_validation = None

    read = PackageRead.model_validate(FakeORM())

    assert read.id == 1
    assert read.name == "Europa"
    assert read.destination == "París"
    assert read.status is ReviewStatus.PENDING
    assert read.creation_date == date(2026, 1, 1)
    assert read.admin_id == 1
    assert read.categories == []
    assert read.approved_itineraries == 0
    assert read.total_itineraries == 1
    assert read.enrolled == 0
    assert read.admin_name == "Ana"
    assert read.people == []
    assert read.my_permissions == []
    assert read.can_edit is True
    assert read.can_validate is False
    assert read.last_validation is None
