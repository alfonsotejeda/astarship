"""Attraction schema."""

from pydantic import BaseModel, Field, model_validator

from app.schemas.activity import ActivityRead
from app.schemas.base import ORMSchema
from app.services.attraction_network.tariff import TravelMode


class AttractionCreate(BaseModel):
    """Fields required to create an attraction."""

    name: str = Field(min_length=1, max_length=255)
    address: str = Field(min_length=1, max_length=255)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    city_id: int | None = None


class AttractionUpdate(BaseModel):
    """Fields allowed when updating an attraction; none of them can be set to null."""

    name: str | None = Field(default=None, min_length=1, max_length=255)
    address: str | None = Field(default=None, min_length=1, max_length=255)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    city_id: int | None = None

    @model_validator(mode="after")
    def _reject_explicit_null(self) -> "AttractionUpdate":
        """Omit a field to leave it unchanged; sending null for it is an error."""
        for field in self.model_fields_set:
            if getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self


class AttractionRead(ORMSchema):
    """Attraction fields returned by the API."""

    id: int
    name: str
    address: str
    latitude: float
    longitude: float
    city_id: int | None = None


class AttractionConnection(BaseModel):
    """A connection to another attraction of the network, rounded for display (RF-32)."""

    attraction_id: int
    name: str
    meters: int
    minutes: int  # at least 1, a connection never takes no time
    cost: float  # USD, two decimals
    mode: TravelMode


class AttractionRoute(BaseModel):
    """A route over the network with its totals, rounded for display (RF-33)."""

    minutes: int  # 0 when the group is already there
    cost: float  # USD, two decimals
    meters: int
    legs: list[AttractionConnection]  # each leg arrives at the next attraction of the route


class AttractionAlternative(BaseModel):
    """An activity that can replace one that can't take place, and how to get there (RF-33)."""

    activity: ActivityRead
    quickest: AttractionRoute
    cheapest: AttractionRoute | None  # None when, going the cheapest way, time runs out


class AttractionSummary(AttractionRead):
    """An attraction as the list shows it, with how many activities take place there."""

    activity_count: int


class AttractionDetail(AttractionSummary):
    """An attraction with its activities and its connections in the network, quickest first."""

    activities: list[ActivityRead]
    connections: list[AttractionConnection]
