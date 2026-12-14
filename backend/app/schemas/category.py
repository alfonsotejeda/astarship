"""Category schema."""

from typing import Annotated

from pydantic import BaseModel, StringConstraints

from app.schemas.base import ORMSchema

# Spaces around the name are dropped, so "  " counts as empty
CategoryName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)
]


class CategoryCreate(BaseModel):
    """Schema for creating a category."""

    name: CategoryName


class CategoryUpdate(BaseModel):
    """Schema for updating a category."""

    name: CategoryName


class CategoryRead(ORMSchema):
    """Schema for reading a category."""

    id: int
    name: str
