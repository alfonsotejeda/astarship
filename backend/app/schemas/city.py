"""City schema."""

from typing import Annotated

from pydantic import BaseModel, StringConstraints

from app.schemas.base import ORMSchema


class CityCreate(BaseModel):
    """Fields to add a city; spaces around the name are dropped."""

    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]


class CityRead(ORMSchema):
    """A city as the API returns it."""

    id: int
    name: str
