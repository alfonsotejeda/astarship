"""Coverage schema tests."""
import pytest
from pydantic import ValidationError

from app.schemas.coverage import (
    CoverageCreate,
    CoverageRead,
    CoverageUpdate,
)

# ==========================================
# TESTS FOR: CoverageCreate
# ==========================================

def test_category_package_create_valid():
    """The schema can be created with valid data."""
    data = {"category_id": 1, "package_id": 5}
    schema = CoverageCreate(**data)
    
    assert schema.category_id == 1
    assert schema.package_id == 5


@pytest.mark.parametrize(
    "invalid_data",
    [
        {"category_id": "no-es-un-entero", "package_id": 5},  # Invalid category ID (string)
        {"category_id": 1, "package_id": "tambien-invalido"},    # Invalid package ID (string)
        {"category_id": 1},                                     # Missing package_id
        {"package_id": 5},                                      # Missing category_id
        {},                                                     # Empty
    ],
)
def test_category_package_create_invalid(invalid_data):
    """Pydantic rejects wrong data on creation."""
    with pytest.raises(ValidationError):
        CoverageCreate(**invalid_data)


# ==========================================
# TESTS FOR: CoverageUpdate
# ==========================================

def test_category_package_update_valid():
    """The update schema accepts valid data."""
    data = {"category_id": 2, "package_id": 10}
    schema = CoverageUpdate(**data)
    
    assert schema.category_id == 2
    assert schema.package_id == 10


@pytest.mark.parametrize(
    "invalid_data",
    [
        {"category_id": 2, "package_id": None},
        {"category_id": "abc", "package_id": 10},
        {},
    ],
)
def test_category_package_update_invalid(invalid_data):
    """Pydantic fails if required fields are missing or have the wrong type."""
    with pytest.raises(ValidationError):
        CoverageUpdate(**invalid_data)


# ==========================================
# TESTS FOR: CoverageRead
# ==========================================

def test_category_package_read_from_attributes():
    """
    The read schema (ORMSchema) can be built from the attributes
    of an object (from_attributes=True or similar).
    """
    # A fake database object (or a plain object with attributes)
    class FakeDBModel:
        def __init__(self, category_id, package_id):
            self.category_id = category_id
            self.package_id = package_id

    db_object = FakeDBModel(category_id=3, package_id=7)
    
    # Depends on how ORMSchema is configured (Pydantic v2 uses model_validate)
    schema = CoverageRead.model_validate(db_object)

    assert schema.category_id == 3
    assert schema.package_id == 7