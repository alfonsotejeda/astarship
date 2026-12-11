"""Tests for the Attraction model."""

from app.models.attraction import Attraction


def test_table_name():
    assert Attraction.__tablename__ == "attractions"


def test_expected_columns():
    columns = {c.name for c in Attraction.__table__.columns}

    assert columns == {"id", "name", "address", "latitude", "longitude", "city_id"}


def test_only_the_city_is_nullable():
    """Attractions registered before there were cities have none."""
    assert {c.name for c in Attraction.__table__.columns if c.nullable} == {"city_id"}


def test_city_id_references_cities():
    (fk,) = Attraction.__table__.c.city_id.foreign_keys

    assert fk.target_fullname == "cities.id"


def test_activities_relationship_points_back_to_attraction():
    from app.models.activity import Activity

    assert Attraction.activities.property.mapper.class_ is Activity
    assert Attraction.activities.property.back_populates == "attraction"