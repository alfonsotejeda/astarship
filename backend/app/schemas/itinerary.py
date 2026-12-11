"""Itinerary schema."""

from datetime import date, datetime, time
from typing import Literal, Self

from pydantic import BaseModel, Field, model_validator

from app.models.status import ItineraryStatus
from app.schemas.base import ORMSchema
from app.schemas.itinerary_composition import PlannedActivity
from app.schemas.proportion_category import ProportionCategoryParam
from app.schemas.proportion_type import ProportionTypeParam


class ItineraryCreate(BaseModel):
    """Fields required to create an itinerary; it is always born pending."""

    creation_date: date
    activity_count: int
    package_id: int
    guide_id: int


class ItineraryUpdate(BaseModel):
    """Fields allowed when updating an itinerary; validations and approvals change its status."""

    creation_date: date | None = None
    activity_count: int | None = None


class ItineraryRead(ORMSchema):
    """Itinerary fields returned by the API."""

    id: int
    creation_date: date
    submitted_date: date | None = None
    status: ItineraryStatus
    activity_count: int
    package_id: int
    guide_id: int


class ItineraryStop(BaseModel):
    """An activity of the itinerary with when it starts and where it takes place."""

    activity_id: int
    order: int
    start_time: time
    activity_name: str
    attraction_id: int
    attraction_name: str
    activity_type_code: str
    effort_level: int
    duration_minutes: int


class ItineraryDay(BaseModel):
    """The stops of one day, in the order they are visited.

    A day is a number, not a date: the itinerary is a plan, and it gets dates once a group
    travels with it.
    """

    day: int
    stops: list[ItineraryStop]


# What the viewer may do with an itinerary: a guide with CanValidate validates it (RN-07),
# the operations manager approves or rejects it
ReviewAction = Literal["validate", "approve"]


class EffortCounts(BaseModel):
    """How many activities of the itinerary have low (1), medium (2) and high (3) effort."""

    low: int = 0
    medium: int = 0
    high: int = 0


class BalanceCriterion(BaseModel):
    """Balance criterion of an itinerary: what was asked, what was got and if it holds.

    `subject` is the activity type code of a `type_proportion` and the category of a
    `category_coverage` (its id in the generator, its name in the itinerary detail).
    """

    key: Literal["activity_count", "type_proportion", "category_coverage"]
    subject: str | None = None
    target: int
    actual: int
    met: bool


class ItinerarySummary(ItineraryRead):
    """A row of the itinerary list, as the user who asks sees it."""

    package_name: str
    guide_name: str
    # True once the itinerary has been assigned to a tourist, whatever their progress
    assigned: bool
    is_mine: bool
    review: ReviewAction | None
    # How many days the stops take: the highest day number, 0 without stops
    days: int
    effort: EffortCounts
    proportion_types: list[ProportionTypeParam]
    criteria_met: int
    criteria_total: int


class PackageHistoryItem(BaseModel):
    """Another itinerary of the same package, with the observations of its last review."""

    itinerary_id: int
    date: date
    status: ItineraryStatus
    assigned: bool
    observations: str | None


class ItineraryDetail(ItineraryRead):
    """An itinerary with what its detail screen shows, as the user who asks sees it."""

    package_name: str
    package_categories: list[str]
    guide_name: str
    is_mine: bool
    # True once the itinerary has been assigned to a tourist, whatever their progress
    assigned: bool
    review: ReviewAction | None
    proportion_types: list[ProportionTypeParam]
    days: list[ItineraryDay]
    criteria: list[BalanceCriterion]
    history: list[PackageHistoryItem]


class ItineraryGenerate(BaseModel):
    """Parameters to generate an itinerary from the candidate activities chosen by a guide."""

    package_id: int
    days: int = Field(ge=1)
    activity_count: int = Field(ge=1)
    candidate_ids: list[int] = Field(min_length=1)
    proportion_types: list[ProportionTypeParam] = Field(default_factory=list)
    proportion_categories: list[ProportionCategoryParam] = Field(default_factory=list)

    @model_validator(mode="after")
    def check_consistency(self) -> Self:
        """Reject repeated entries, proportions over 100 % and more days than activities."""
        codes = [p.activity_type_code for p in self.proportion_types]
        category_ids = [p.category_id for p in self.proportion_categories]
        if any(len(set(ids)) != len(ids) for ids in (self.candidate_ids, codes, category_ids)):
            raise ValueError("candidates and proportions must not repeat")
        if any(
            sum(p.value for p in proportions) > 100
            for proportions in (self.proportion_types, self.proportion_categories)
        ):
            raise ValueError("proportions must not add up to more than 100")
        if self.days > self.activity_count:
            raise ValueError("days must not exceed activity_count")
        return self


class ItineraryPlan(BaseModel):
    """Preview of a generated itinerary, not saved yet."""

    compositions: list[PlannedActivity]
    criteria: list[BalanceCriterion]


class ItineraryGenerated(ItineraryDetail):
    """An itinerary just generated and saved, as its detail shows it, and when it was made.

    The generator screen shows the same detail the itinerary will have afterwards, so the
    guide reviews exactly what they submit.
    """

    generated_at: datetime
