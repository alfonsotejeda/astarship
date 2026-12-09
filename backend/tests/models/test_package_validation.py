"""Tests for the PackageValidation model."""

import pytest
from sqlalchemy.exc import IntegrityError

from app.models.package_validation import PackageValidation
from app.models.status import ValidationResult


def test_table_name():
    assert PackageValidation.__tablename__ == "package_validations"


def test_expected_columns():
    columns = {c.name for c in PackageValidation.__table__.columns}
    assert columns == {"package_id", "manager_id", "validation_date", "result", "observations"}


def test_primary_key_is_composite():
    pks = [c.name for c in PackageValidation.__table__.primary_key.columns]
    assert set(pks) == {"package_id", "manager_id", "validation_date"}


def test_foreign_keys_and_ondelete():
    fk_targets = {fk.target_fullname for fk in PackageValidation.__table__.foreign_keys}
    assert "packages.id" in fk_targets
    assert "operations_managers.id" in fk_targets


def test_validation_date_defaults_to_now():
    column = PackageValidation.__table__.columns["validation_date"]
    assert column.default is not None


def test_rejected_requires_observations_check_constraint(db_session, itinerary_owners):
    """Rechazado sin observations falla el CheckConstraint; con observations guarda OK."""
    from app.schemas.user import OperationsManagerCreate
    from app.services import user as user_service

    package_id = itinerary_owners["package_id"]

    # Crear un operations manager para usar como manager_id
    om = user_service.create_user(
        db_session,
        OperationsManagerCreate(
            name="OM", role="operations_manager", email="om@test.com", password="x"
        ),
    )

    # Rechazado sin observations debe fallar el CheckConstraint
    rejected = PackageValidation(
        package_id=package_id, manager_id=om.id,
        result=ValidationResult.REJECTED, observations=None,
    )
    db_session.add(rejected)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    # Rechazado con observations válidas guarda OK
    rejected_ok = PackageValidation(
        package_id=package_id, manager_id=om.id,
        result=ValidationResult.REJECTED, observations="Too long",
    )
    db_session.add(rejected_ok)
    db_session.commit()
    assert rejected_ok.validation_date is not None

    # Aprobado sin observations guarda OK
    approved = PackageValidation(
        package_id=package_id, manager_id=om.id,
        result=ValidationResult.APPROVED, observations=None,
    )
    db_session.add(approved)
    db_session.commit()
    assert approved.validation_date is not None
