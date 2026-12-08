"""Report routes: the RC queries, as table rows and chart data; the PDF is built by the client."""

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps.auth import require_role
from app.db.session import get_db
from app.models.user.user import UserRole
from app.schemas.report import (
    Rc1Report,
    Rc1SortColumn,
    Rc2Report,
    Rc2SortColumn,
    Rc3Report,
    Rc3SortColumn,
    Rc4Report,
    Rc4SortColumn,
    Rc5Report,
    Rc5Set,
    Rc5SortColumn,
    Rc6AbandonmentSortColumn,
    Rc6Report,
    Rc6RequesterSortColumn,
    SortOrder,
)
from app.services import report as report_service

router = APIRouter(prefix="/reports", tags=["reports"])


def _check_date_range(date_from: date | None, date_to: date | None) -> None:
    """Reject a date range that ends before it starts."""
    if date_from is not None and date_to is not None and date_from > date_to:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="date_from must not be after date_to",
        )


@router.get(
    "/rc1",
    response_model=Rc1Report,
    dependencies=[
        Depends(require_role(UserRole.ADMIN, UserRole.OPERATIONS_MANAGER, UserRole.GUIDE))
    ],
)
def rc1_generated_itineraries(
    package_id: int | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    sort: Rc1SortColumn = Rc1SortColumn.CREATION_DATE,
    order: SortOrder = SortOrder.DESC,
    db: Session = Depends(get_db),
) -> Rc1Report:
    """RC-1: itineraries generated for a package, with creator, creation date and parameters."""
    _check_date_range(date_from, date_to)
    return report_service.rc1_generated_itineraries(db, package_id, date_from, date_to, sort, order)


@router.get(
    "/rc2",
    response_model=Rc2Report,
    dependencies=[
        Depends(require_role(UserRole.ADMIN, UserRole.OPERATIONS_MANAGER, UserRole.GUIDE))
    ],
)
def rc2_most_used_activities(
    package_id: int | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    sort: Rc2SortColumn = Rc2SortColumn.USES,
    order: SortOrder = SortOrder.DESC,
    db: Session = Depends(get_db),
) -> Rc2Report:
    """RC-2: activities most used in a package's final itineraries, by effort and category."""
    _check_date_range(date_from, date_to)
    return report_service.rc2_most_used_activities(db, package_id, date_from, date_to, sort, order)


@router.get(
    "/rc3",
    response_model=Rc3Report,
    dependencies=[
        Depends(require_role(UserRole.ADMIN, UserRole.OPERATIONS_MANAGER, UserRole.GUIDE))
    ],
)
def rc3_reviewed_itineraries(
    reviewer_id: int | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    sort: Rc3SortColumn = Rc3SortColumn.REVIEW_DATE,
    order: SortOrder = SortOrder.DESC,
    db: Session = Depends(get_db),
) -> Rc3Report:
    """RC-3: itineraries reviewed by a guide or manager, with date, result and observations."""
    _check_date_range(date_from, date_to)
    return report_service.rc3_reviewed_itineraries(
        db, reviewer_id, date_from, date_to, sort, order
    )


@router.get(
    "/rc4",
    response_model=Rc4Report,
    dependencies=[
        Depends(require_role(UserRole.ADMIN, UserRole.OPERATIONS_MANAGER, UserRole.GUIDE))
    ],
)
def rc4_tourist_experience(
    itinerary_id: int | None = None,
    group_id: int | None = None,
    sort: Rc4SortColumn = Rc4SortColumn.EFFORT,
    order: SortOrder = SortOrder.ASC,
    db: Session = Depends(get_db),
) -> Rc4Report:
    """RC-4: tourist experience of an itinerary's activities, by effort level."""
    return report_service.rc4_tourist_experience(db, itinerary_id, group_id, sort, order)


@router.get(
    "/rc5",
    response_model=Rc5Report,
    dependencies=[
        Depends(require_role(UserRole.ADMIN, UserRole.OPERATIONS_MANAGER, UserRole.GUIDE))
    ],
)
def rc5_compare_packages(
    set: Rc5Set = Rc5Set.ALL,
    date_from: date | None = None,
    date_to: date | None = None,
    sort: Rc5SortColumn = Rc5SortColumn.PACKAGE,
    order: SortOrder = SortOrder.ASC,
    db: Session = Depends(get_db),
) -> Rc5Report:
    """RC-5: compare itineraries of different packages against their parametrization."""
    _check_date_range(date_from, date_to)
    return report_service.rc5_compare_packages(db, set, date_from, date_to, sort, order)


@router.get(
    "/rc6",
    response_model=Rc6Report,
    dependencies=[
        Depends(require_role(UserRole.ADMIN, UserRole.OPERATIONS_MANAGER, UserRole.GUIDE))
    ],
)
def rc6_effort_and_rating(
    package_id: int | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    abandonment_sort: Rc6AbandonmentSortColumn = Rc6AbandonmentSortColumn.ABANDONMENT,
    abandonment_order: SortOrder = SortOrder.DESC,
    requesters_sort: Rc6RequesterSortColumn = Rc6RequesterSortColumn.TOURIST,
    requesters_order: SortOrder = SortOrder.ASC,
    db: Session = Depends(get_db),
) -> Rc6Report:
    """RC-6: effort ↔ rating correlation, top abandoned activities and requesters."""
    _check_date_range(date_from, date_to)
    return report_service.rc6_effort_and_rating(
        db,
        package_id,
        date_from,
        date_to,
        abandonment_sort,
        abandonment_order,
        requesters_sort,
        requesters_order,
    )
