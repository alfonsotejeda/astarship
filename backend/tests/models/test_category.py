"""Tests for the Category model."""

import pytest
from sqlalchemy.exc import IntegrityError

from app.models.category import Category


def test_table_name():
    assert Category.__tablename__ == "categories"


def test_expected_columns():
    columns = {c.name for c in Category.__table__.columns}
    assert columns == {"id", "name"}


def test_name_is_unique_and_not_nullable():
    columns = Category.__table__.columns
    assert columns["name"].unique is True
    assert columns["name"].nullable is False


def test_primary_key_is_id():
    pks = [c.name for c in Category.__table__.primary_key.columns]
    assert pks == ["id"]


def test_duplicate_name_raises_integrity_error(db_session):
    db_session.add(Category(name="Aventura"))
    db_session.commit()
    with pytest.raises(IntegrityError):
        db_session.add(Category(name="Aventura"))
        db_session.commit()
    db_session.rollback()


def test_null_name_raises_integrity_error(db_session):
    with pytest.raises(IntegrityError):
        db_session.add(Category(name=None))
        db_session.commit()
    db_session.rollback()


def test_category_can_be_created_and_queried(db_session):
    category = Category(name="Nature")
    db_session.add(category)
    db_session.commit()
    db_session.refresh(category)

    assert category.id is not None
    assert category.name == "Nature"
