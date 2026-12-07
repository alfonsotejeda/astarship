"""ModificationRequest schema."""

from datetime import date, datetime

from pydantic import BaseModel, Field, field_validator

from app.models.status import ModificationRequestStatus
from app.schemas.base import ORMSchema


def _strip_required_text(value: str) -> str:
    """Trim the text and reject one made only of whitespace."""
    value = value.strip()
    if not value:
        raise ValueError("This field cannot be blank")
    return value


class ModificationRequestCreate(BaseModel):
    """Fields a tourist sends to request a change; the guide defaults to its travel group one."""

    description: str = Field(min_length=1)
    guide_id: int | None = None
    assignment_date: date
    request_date: datetime = Field(default_factory=datetime.now)

    @field_validator("description")
    @classmethod
    def strip_description(cls, value: str) -> str:
        """Trim the explanation before storing it."""
        return _strip_required_text(value)


class ModificationRequestAsk(BaseModel):
    """Payload of POST /modification-requests, as sent by the tourist screen."""

    itinerary_id: int
    activity_ids: list[int] = Field(default_factory=list)
    description: str = Field(min_length=1)
    # The extra guide the tourist wants to handle it (RF-30); None means the assigned guide.
    support_guide_id: int | None = None

    @field_validator("description")
    @classmethod
    def strip_description(cls, value: str) -> str:
        """Trim the explanation before storing it."""
        return _strip_required_text(value)


class ModificationRequestUpdate(BaseModel):
    """Fields allowed when handling a modification request."""

    description: str | None = Field(default=None, min_length=1)
    status: ModificationRequestStatus | None = None
    result: str | None = None
    new_itinerary_id: int | None = None
    # The frontend sends it to decide whether to notify the tourist; there is no queue yet.
    notify_tourist: bool = True

    @field_validator("description")
    @classmethod
    def strip_description(cls, value: str | None) -> str | None:
        """Trim an edited explanation, rejecting one made only of whitespace."""
        return None if value is None else _strip_required_text(value)

    @field_validator("result")
    @classmethod
    def strip_result(cls, value: str | None) -> str | None:
        """Trim the result before storing it."""
        return value.strip() if value is not None else None


class ModificationRequestRead(ORMSchema):
    """ModificationRequest fields returned by the API."""

    itinerary_id: int
    tourist_id: int
    guide_id: int
    assignment_date: date
    description: str
    status: ModificationRequestStatus
    result: str | None
    request_date: datetime


class ModificationRequestDetail(ORMSchema):
    """ModificationRequest with the names and activities the Requests screen shows."""

    id: int
    itinerary_id: int
    package_id: int
    package_name: str
    tourist_id: int
    tourist_name: str
    group_name: str | None
    guide_name: str
    support_guide_name: str | None
    is_support: bool
    request_date: datetime
    description: str
    activity_names: list[str]
    status: ModificationRequestStatus
    result: str | None
    new_itinerary_id: int | None


class SupportGuideRead(BaseModel):
    """Another guide of the package that can support a modification request (RF-30)."""

    id: int
    name: str
    specialty: str | None
