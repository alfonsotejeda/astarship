"""Tests for the report schemas."""

from datetime import date

import pytest
from pydantic import ValidationError

from app.models.status import ItineraryStatus
from app.schemas.report import (
    EffortLevel,
    Rc1CategoryParam,
    Rc1ChartPoint,
    Rc1Report,
    Rc1Row,
    Rc1SortColumn,
    Rc1TypeParam,
    Rc2ChartPoint,
    Rc2Report,
    Rc2Row,
    Rc2Summary,
    Rc3ChartPoint,
    Rc3Report,
    Rc3Reviewer,
    Rc3Row,
    Rc3Summary,
    Rc4ChartPoint,
    Rc4Group,
    Rc4Itinerary,
    Rc4Report,
    Rc4Row,
    Rc4Summary,
    Rc5Report,
    Rc5Row,
    Rc5Set,
    Rc5SortColumn,
    Rc5Summary,
    Rc5TypeChartPoint,
    Rc5TypeValue,
    Rc6AbandonmentRow,
    Rc6EffortSummary,
    Rc6PackagePoint,
    Rc6Report,
    Rc6RequesterRow,
    Rc6ScatterPoint,
    Rc6Summary,
    Rc6Trend,
    SortOrder,
)


def test_sort_order_enum_values():
    assert SortOrder.ASC == "asc"
    assert SortOrder.DESC == "desc"


def test_effort_level_enum_values():
    assert EffortLevel.LOW == "low"
    assert EffortLevel.MEDIUM == "medium"
    assert EffortLevel.HIGH == "high"


def test_rc5_set_enum_values():
    assert Rc5Set.ALL == ""
    assert Rc5Set.APPROVED == "approved"
    assert Rc5Set.ASSIGNED == "assigned"
    assert Rc5Set.VALIDATED == "validated"
    assert Rc5Set.PENDING == "pending"
    assert Rc5Set.REJECTED == "rejected"


def test_rc1_sort_column_enum_values():
    assert Rc1SortColumn.ID == "id"
    assert Rc1SortColumn.PACKAGE == "package"
    assert Rc1SortColumn.CREATOR == "creator"
    assert Rc1SortColumn.CREATION_DATE == "creation_date"
    assert Rc1SortColumn.STATUS == "status"
    assert Rc1SortColumn.ACTIVITY_COUNT == "activity_count"


def test_rc1_type_param_requires_fields():
    with pytest.raises(ValidationError):
        Rc1TypeParam()

    tp = Rc1TypeParam(activity_type_code="hike", activity_type_name="Hike", value=40)
    assert tp.value == 40


def test_rc1_category_param_requires_fields():
    with pytest.raises(ValidationError):
        Rc1CategoryParam()

    cp = Rc1CategoryParam(category_id=1, category_name="Nature", value=60)
    assert cp.category_id == 1


def test_rc1_row_requires_fields():
    with pytest.raises(ValidationError):
        Rc1Row()

    row = Rc1Row(
        id=1,
        package_id=1,
        package_name="Andes",
        guide_id=2,
        creator="Gil",
        creation_date=date(2026, 1, 1),
        status=ItineraryStatus.PENDING,
        activity_count=3,
        proportion_types=[],
        proportion_categories=[],
    )

    assert row.status is ItineraryStatus.PENDING
    assert row.proportion_types == []


def test_rc1_report_requires_rows_and_chart():
    with pytest.raises(ValidationError):
        Rc1Report()

    report = Rc1Report(rows=[], chart=[])
    assert report.rows == []
    assert report.chart == []


def test_rc1_chart_point_requires_fields():
    cp = Rc1ChartPoint(guide_id=1, creator="Gil", status=ItineraryStatus.APPROVED, count=2)
    assert cp.count == 2


def test_rc2_row_requires_effort_level_enum():
    with pytest.raises(ValidationError):
        Rc2Row(effort="invalid")

    row = Rc2Row(
        activity_id=1,
        activity_name="Hike",
        category_id=1,
        category_name="Nature",
        activity_type_code="hike",
        activity_type_name="Hike",
        effort=EffortLevel.HIGH,
        uses=3,
        percentage=50.0,
    )

    assert row.effort is EffortLevel.HIGH


def test_rc2_chart_point_requires_fields():
    cp = Rc2ChartPoint(
        category_id=1, category="Nature", low=1, medium=2, high=0
    )
    assert cp.low == 1


def test_rc2_summary_requires_fields():
    with pytest.raises(ValidationError):
        Rc2Summary()

    summary = Rc2Summary(
        final_itineraries=4,
        distinct_activities=3,
        total_uses=7,
        high_effort_uses=3,
    )
    assert summary.total_uses == 7


def test_rc2_report_requires_rows_chart_summary():
    with pytest.raises(ValidationError):
        Rc2Report()

    report = Rc2Report(
        rows=[], chart=[],
        summary=Rc2Summary(
            final_itineraries=0, distinct_activities=0, total_uses=0, high_effort_uses=0
        ),
    )
    assert report.rows == []


def test_rc3_row_requires_fields():
    with pytest.raises(ValidationError):
        Rc3Row()

    row = Rc3Row(
        key="k-1",
        itinerary_id=1,
        package_name="Andes",
        guide_name="Gil",
        reviewer_id=2,
        reviewer_name="Marta",
        review_date=date(2026, 1, 15),
        result=ItineraryStatus.APPROVED,
        observations=None,
    )
    assert row.reviewer_name == "Marta"


def test_rc3_chart_point_requires_fields():
    cp = Rc3ChartPoint(
        month="2026-01", label="ene 2026", approved=0, returned=0, validated=1
    )
    assert cp.validated == 1


def test_rc3_summary_requires_fields():
    with pytest.raises(ValidationError):
        Rc3Summary()

    summary = Rc3Summary(validations=4, approved=1, returned=2, itineraries=3)
    assert summary.approved == 1


def test_rc3_reviewer_requires_fields():
    with pytest.raises(ValidationError):
        Rc3Reviewer()

    reviewer = Rc3Reviewer(id=2, name="Marta")
    assert reviewer.name == "Marta"


def test_rc3_report_requires_rows_chart_summary_reviewers():
    with pytest.raises(ValidationError):
        Rc3Report()

    report = Rc3Report(
        rows=[], chart=[],
        summary=Rc3Summary(validations=0, approved=0, returned=0, itineraries=0),
        reviewers=[],
    )
    assert report.reviewers == []


def test_rc4_row_requires_effort_level_enum():
    with pytest.raises(ValidationError):
        Rc4Row(effort="invalid")

    row = Rc4Row(
        id=1,
        activity_name="Canyon",
        effort=EffortLevel.LOW,
        visits=3,
        completed=2,
        rating=4.5,
        satisfaction=66.6,
        abandonment=33.3,
    )
    assert row.effort is EffortLevel.LOW


def test_rc4_chart_point_requires_fields():
    cp = Rc4ChartPoint(
        effort=EffortLevel.HIGH, label="Alto", satisfaction=80.0, abandonment=20.0
    )
    assert cp.effort is EffortLevel.HIGH


def test_rc4_summary_requires_fields():
    with pytest.raises(ValidationError):
        Rc4Summary()

    summary = Rc4Summary(
        visits=8, completed=5, skipped=3, rated=5, tourists=3,
        rating=3.8, satisfaction=62.5, abandonment=37.5,
    )
    assert summary.visits == 8


def test_rc4_itinerary_and_group_requires_fields():
    itin = Rc4Itinerary(id=1, package_name="Andes")
    assert itin.package_name == "Andes"

    group = Rc4Group(id=2, name="Alpha")
    assert group.name == "Alpha"


def test_rc4_report_requires_all_fields():
    with pytest.raises(ValidationError):
        Rc4Report()

    report = Rc4Report(
        rows=[], chart=[],
        summary=Rc4Summary(
            visits=0, completed=0, skipped=0, rated=0, tourists=0,
            rating=None, satisfaction=0.0, abandonment=0.0,
        ),
        itineraries=[], groups=[],
    )
    assert report.groups == []


def test_rc5_sort_column_enum_values():
    assert Rc5SortColumn.ID == "id"
    assert Rc5SortColumn.BALANCED == "balanced"


def test_rc5_type_value_requires_fields():
    with pytest.raises(ValidationError):
        Rc5TypeValue()

    v = Rc5TypeValue(
        activity_type_code="visita",
        activity_type_name="Visita",
        count=3,
    )
    assert v.count == 3


def test_rc5_type_chart_point_requires_fields():
    cp = Rc5TypeChartPoint(
        package_id=1, package_name="Andes", visita=2, excursion=1, taller=0
    )
    assert cp.visita == 2


def test_rc5_row_requires_fields():
    with pytest.raises(ValidationError):
        Rc5Row()

    row = Rc5Row(
        id=1,
        package_id=1,
        package_name="Andes",
        creation_date=date(2026, 1, 1),
        status=ItineraryStatus.APPROVED,
        assigned=True,
        activity_count=3,
        activity_types=[],
        proportion=[33, 33, 34],
        covered_categories=2,
        package_categories=2,
        high_effort=1,
        criteria_met=2,
        criteria_total=3,
        balanced=True,
    )
    assert row.balanced is True


def test_rc5_summary_requires_fields():
    with pytest.raises(ValidationError):
        Rc5Summary()

    summary = Rc5Summary(
        itineraries=3, packages=2, activities=6,
        balanced=1, unbalanced=2, high_effort=2,
    )
    assert summary.high_effort == 2


def test_rc5_report_requires_rows_type_chart_effort_chart_summary():
    with pytest.raises(ValidationError):
        Rc5Report()

    report = Rc5Report(
        rows=[], type_chart=[], effort_chart=[],
        summary=Rc5Summary(
            itineraries=0, packages=0, activities=0,
            balanced=0, unbalanced=0, high_effort=0,
        ),
    )
    assert report.type_chart == []


def test_rc6_scatter_point_requires_fields():
    sp = Rc6ScatterPoint(
        package_id=1, package_name="Andes", effort=EffortLevel.HIGH,
        effort_value=3, rating=4.0, visits=3, rated=3,
    )
    assert sp.rating == 4.0


def test_rc6_trend_requires_fields():
    trend = Rc6Trend(
        slope=0.5, intercept=1.0, correlation=0.9,
        from_=(1.0, 2.0), to=(3.0, 4.0),
    )
    assert trend.correlation == 0.9


def test_rc6_package_point_requires_fields():
    pp = Rc6PackagePoint(
        package_id=1, package_name="Andes", low=1.0, medium=2.0, high=3.0
    )
    assert pp.low == 1.0


def test_rc6_effort_summary_requires_fields():
    es = Rc6EffortSummary(
        effort=EffortLevel.LOW, label="Bajo", visits=5, rated=4,
        rating=4.0, abandonment=20.0,
    )
    assert es.abandonment == 20.0


def test_rc6_abandonment_row_requires_fields():
    ar = Rc6AbandonmentRow(
        id="a-1", activity_id=1, activity_name="Hike", effort=EffortLevel.MEDIUM,
        package_id=1, package_name="Andes", guide_id=2, guide_name="Gil",
        visits=3, completed=2, skipped=1, abandonment=33.3, rating=3.5,
    )
    assert ar.skipped == 1


def test_rc6_requester_row_requires_fields():
    rr = Rc6RequesterRow(
        id="r-1", tourist_id=1, tourist_name="Ada", group_id=1, group_name="Alpha",
        package_id=1, package_name="Andes", requests=1, visits=1, rated=1,
        rating=4.0, group_rating=3.0, difference=1.0,
    )
    assert rr.difference == 1.0


def test_rc6_summary_requires_fields():
    with pytest.raises(ValidationError):
        Rc6Summary()

    summary = Rc6Summary(
        packages=2, activities=5, visits=10, completed=7, skipped=3,
        rated=7, rating=3.8, abandonment=30.0, requesters=2, requests=2,
    )
    assert summary.requests == 2


def test_rc6_report_requires_all_fields():
    with pytest.raises(ValidationError):
        Rc6Report()

    report = Rc6Report(
        scatter=[], package_chart=[], effort_summary=[], abandonment=[],
        requesters=[], trend=None,
        summary=Rc6Summary(
            packages=0, activities=0, visits=0, completed=0, skipped=0,
            rated=0, rating=None, abandonment=0.0, requesters=0, requests=0,
        ),
    )
    assert report.requesters == []
