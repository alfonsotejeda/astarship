"""Report schemas."""

from datetime import date
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from app.models.status import ItineraryStatus


class SortOrder(StrEnum):
    """Direction a report is sorted in."""

    ASC = "asc"
    DESC = "desc"


class EffortLevel(StrEnum):
    """Effort band shown in the reports, derived from the activity's numeric level."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class Rc5Set(StrEnum):
    """Subset of itineraries the RC-5 comparison is restricted to."""

    ALL = ""
    APPROVED = "approved"
    ASSIGNED = "assigned"
    VALIDATED = "validated"
    PENDING = "pending"
    REJECTED = "rejected"


class Rc1SortColumn(StrEnum):
    """Columns the RC-1 table can be sorted by."""

    ID = "id"
    PACKAGE = "package"
    CREATOR = "creator"
    CREATION_DATE = "creation_date"
    STATUS = "status"
    ACTIVITY_COUNT = "activity_count"


class Rc1TypeParam(BaseModel):
    """Activity type proportion used to generate an itinerary."""

    activity_type_code: str
    activity_type_name: str
    value: int


class Rc1CategoryParam(BaseModel):
    """Category proportion used to generate an itinerary."""

    category_id: int
    category_name: str
    value: int


class Rc1Row(BaseModel):
    """Generated itinerary with its creator, creation date and generation parameters."""

    id: int
    package_id: int
    package_name: str
    guide_id: int
    creator: str
    creation_date: date
    status: ItineraryStatus
    activity_count: int
    proportion_types: list[Rc1TypeParam]
    proportion_categories: list[Rc1CategoryParam]


class Rc1ChartPoint(BaseModel):
    """Number of itineraries a guide created that are in a given status."""

    guide_id: int
    creator: str
    status: ItineraryStatus
    count: int


class Rc1Report(BaseModel):
    """RC-1 table rows and the creator by status chart data."""

    rows: list[Rc1Row]
    chart: list[Rc1ChartPoint]


class Rc5SortColumn(StrEnum):
    """Columns the RC-5 table can be sorted by."""

    ID = "id"
    PACKAGE = "package_name"
    CREATION_DATE = "creation_date"
    STATUS = "status"
    ASSIGNED = "assigned"
    ACTIVITY_COUNT = "activity_count"
    PROPORTION = "proportion"
    COVERAGE = "covered_categories"
    PACKAGE_CATEGORIES = "package_categories"
    HIGH_EFFORT = "high_effort"
    CRITERIA_MET = "criteria_met"
    BALANCED = "balanced"


class Rc5TypeValue(BaseModel):
    """Number of activities of one type in an itinerary."""

    activity_type_code: str
    activity_type_name: str
    count: int


class Rc5TypeChartPoint(BaseModel):
    """Activities of a package stacked by activity type."""

    package_id: int
    package_name: str
    visita: int
    excursion: int
    taller: int


class Rc5EffortChartPoint(BaseModel):
    """Activities of a package stacked by effort band, with the English band keys."""

    package_id: int
    package_name: str
    low: int
    medium: int
    high: int


class Rc5Row(BaseModel):
    """An itinerary compared with its package's parametrization and coverage."""

    id: int
    package_id: int
    package_name: str
    creation_date: date
    status: ItineraryStatus
    assigned: bool
    activity_count: int
    activity_types: list[Rc5TypeValue]
    proportion: list[int]
    covered_categories: int
    package_categories: int
    high_effort: int
    criteria_met: int
    criteria_total: int
    balanced: bool


class Rc5Summary(BaseModel):
    """Totals shown in the RC-5 tiles."""

    itineraries: int
    packages: int
    activities: int
    balanced: int
    unbalanced: int
    high_effort: int


class Rc5Report(BaseModel):
    """RC-5 table rows, the two package charts and the summary tiles."""

    rows: list[Rc5Row]
    type_chart: list[Rc5TypeChartPoint]
    effort_chart: list[Rc5EffortChartPoint]
    summary: Rc5Summary


class Rc2SortColumn(StrEnum):
    """Columns the RC-2 table can be sorted by."""

    ACTIVITY_ID = "activity_id"
    ACTIVITY_NAME = "activity_name"
    CATEGORY_ID = "category_id"
    CATEGORY = "category_name"
    ACTIVITY_TYPE_CODE = "activity_type_code"
    ACTIVITY_TYPE = "activity_type_name"
    EFFORT = "effort"
    USES = "uses"
    PERCENTAGE = "percentage"


class Rc2Row(BaseModel):
    """Activity used in final itineraries, with its category, type and effort band."""

    activity_id: int
    activity_name: str
    category_id: int
    category_name: str
    activity_type_code: str
    activity_type_name: str
    effort: EffortLevel
    uses: int
    percentage: float


class Rc2ChartPoint(BaseModel):
    """Uses of one category's activities, stacked by effort level."""

    category_id: int
    category: str
    low: int
    medium: int
    high: int


class Rc2Summary(BaseModel):
    """Totals shown in the RC-2 tiles."""

    final_itineraries: int
    distinct_activities: int
    total_uses: int
    high_effort_uses: int


class Rc2Report(BaseModel):
    """RC-2 table rows, the category by effort chart data and the summary tiles."""

    rows: list[Rc2Row]
    chart: list[Rc2ChartPoint]
    summary: Rc2Summary


class Rc3SortColumn(StrEnum):
    """Columns the RC-3 table can be sorted by."""

    ITINERARY_ID = "itinerary_id"
    PACKAGE = "package_name"
    GUIDE = "guide_name"
    REVIEWER = "reviewer_name"
    REVIEW_DATE = "review_date"
    RESULT = "result"
    OBSERVATIONS = "observations"


class Rc3Row(BaseModel):
    """One review of an itinerary, made by a guide or the operations manager."""

    key: str
    itinerary_id: int
    package_name: str
    guide_name: str
    reviewer_id: int
    reviewer_name: str
    review_date: date
    result: ItineraryStatus
    observations: str | None


class Rc3ChartPoint(BaseModel):
    """Reviews of one month, grouped by their result."""

    month: str
    label: str
    approved: int
    returned: int
    validated: int


class Rc3Summary(BaseModel):
    """Totals shown in the RC-3 tiles."""

    validations: int
    approved: int
    returned: int
    itineraries: int


class Rc3Reviewer(BaseModel):
    """Reviewer offered as a filter option."""

    id: int
    name: str


class Rc3Report(BaseModel):
    """RC-3 table rows, the monthly chart, the summary tiles and the reviewer options."""

    rows: list[Rc3Row]
    chart: list[Rc3ChartPoint]
    summary: Rc3Summary
    reviewers: list[Rc3Reviewer]


class Rc4SortColumn(StrEnum):
    """Columns the RC-4 table can be sorted by."""

    ACTIVITY_ID = "id"
    ACTIVITY_NAME = "activity_name"
    EFFORT = "effort"
    VISITS = "visits"
    COMPLETED = "completed"
    RATING = "rating"
    SATISFACTION = "satisfaction"
    ABANDONMENT = "abandonment"


class Rc4Row(BaseModel):
    """Activity of an itinerary with its tourists' experience."""

    id: int
    activity_name: str
    effort: EffortLevel
    visits: int
    completed: int
    rating: float | None
    satisfaction: float
    abandonment: float


class Rc4ChartPoint(BaseModel):
    """Satisfaction and abandonment rates of one effort level."""

    effort: EffortLevel
    label: str
    satisfaction: float
    abandonment: float


class Rc4Summary(BaseModel):
    """Totals shown in the RC-4 tiles."""

    visits: int
    completed: int
    skipped: int
    rated: int
    tourists: int
    rating: float | None
    satisfaction: float
    abandonment: float


class Rc4Itinerary(BaseModel):
    """Itinerary offered as a filter option."""

    id: int
    package_name: str


class Rc4Group(BaseModel):
    """Travel group offered as a filter option."""

    id: int
    name: str


class Rc4Report(BaseModel):
    """RC-4 table rows, effort chart data, summary and filter options."""

    rows: list[Rc4Row]
    chart: list[Rc4ChartPoint]
    summary: Rc4Summary
    itineraries: list[Rc4Itinerary]
    groups: list[Rc4Group]


class Rc6AbandonmentSortColumn(StrEnum):
    """Columns the RC-6 abandonment table can be sorted by."""

    ACTIVITY_NAME = "activity_name"
    GUIDE = "guide_name"
    PACKAGE = "package_name"
    EFFORT = "effort"
    VISITS = "visits"
    SKIPPED = "skipped"
    ABANDONMENT = "abandonment"


class Rc6RequesterSortColumn(StrEnum):
    """Columns the RC-6 requesters table can be sorted by."""

    TOURIST = "tourist_name"
    GROUP = "group_name"
    PACKAGE = "package_name"
    REQUESTS = "requests"
    RATING = "rating"
    GROUP_RATING = "group_rating"
    DIFFERENCE = "difference"


class Rc6ScatterPoint(BaseModel):
    """A package's average rating at one effort level, as a point of the dispersion."""

    package_id: int
    package_name: str
    effort: EffortLevel
    effort_value: int
    rating: float
    visits: int
    rated: int


class Rc6Trend(BaseModel):
    """Linear trend of the effort ↔ rating dispersion, with its Pearson coefficient."""

    model_config = ConfigDict(populate_by_name=True)

    slope: float
    intercept: float
    correlation: float | None
    from_: tuple[float, float] = Field(alias="from")
    to: tuple[float, float]


class Rc6PackagePoint(BaseModel):
    """Average rating of a package at each effort band."""

    package_id: int
    package_name: str
    low: float | None
    medium: float | None
    high: float | None


class Rc6EffortSummary(BaseModel):
    """Visits, ratings and abandonment of one effort band."""

    effort: EffortLevel
    label: str
    visits: int
    rated: int
    rating: float | None
    abandonment: float


class Rc6AbandonmentRow(BaseModel):
    """An activity in a package with its abandonment rate and the guide who created it."""

    id: str
    activity_id: int
    activity_name: str
    effort: EffortLevel
    package_id: int
    package_name: str
    guide_id: int
    guide_name: str
    visits: int
    completed: int
    skipped: int
    abandonment: float
    rating: float | None


class Rc6RequesterRow(BaseModel):
    """A tourist who requested a modification compared with one of their travel groups."""

    id: str
    tourist_id: int
    tourist_name: str
    group_id: int
    group_name: str
    package_id: int
    package_name: str
    requests: int
    visits: int
    rated: int
    rating: float | None
    group_rating: float | None
    difference: float | None


class Rc6Summary(BaseModel):
    """Totals shown in the RC-6 tiles."""

    packages: int
    activities: int
    visits: int
    completed: int
    skipped: int
    rated: int
    rating: float | None
    abandonment: float
    requesters: int
    requests: int


class Rc6Report(BaseModel):
    """RC-6 charts, both result tables, their trend and the summary tiles."""

    scatter: list[Rc6ScatterPoint]
    package_chart: list[Rc6PackagePoint]
    effort_summary: list[Rc6EffortSummary]
    abandonment: list[Rc6AbandonmentRow]
    requesters: list[Rc6RequesterRow]
    trend: Rc6Trend | None
    summary: Rc6Summary
