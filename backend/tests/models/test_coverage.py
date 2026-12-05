"""Test Category Package Model"""

from app.models.coverage import Coverage


def test_table_name():
    assert Coverage.__tablename__ == "coverage"

def test_column_table():
    colums = {c.name for c in Coverage.__table__.columns}

    assert colums == { "category_id", "package_id"}
