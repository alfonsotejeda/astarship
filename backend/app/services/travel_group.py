"""TravelGroup service."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.membership import Membership
from app.models.travel_group import TravelGroup
from app.models.user.user import User
from app.schemas.travel_group import (
    TravelGroupCreate,
    TravelGroupRead,
    TravelGroupSummary,
    TravelGroupUpdate,
)


def list_travel_groups(db: Session) -> list[TravelGroup]:
    """Return all travel groups."""
    return list(db.scalars(select(TravelGroup)))


def list_summaries(db: Session) -> list[TravelGroupSummary]:
    """Return every travel group with its guide's name and tourist count, ordered by id."""
    tourist_count = (
        select(Membership.travel_group_id, func.count().label("count"))
        .group_by(Membership.travel_group_id)
        .subquery()
    )
    rows = db.execute(
        select(TravelGroup, User.name, tourist_count.c.count)
        .join(User, User.id == TravelGroup.guide_id)
        .outerjoin(tourist_count, tourist_count.c.travel_group_id == TravelGroup.id)
        .order_by(TravelGroup.id)
    )
    return [_summary(group, guide_name, count or 0) for group, guide_name, count in rows]


def get_summary(db: Session, travel_group: TravelGroup) -> TravelGroupSummary:
    """Return the travel group with its guide's name and tourist count."""
    guide_name = db.scalar(select(User.name).where(User.id == travel_group.guide_id))
    count = db.scalar(select(func.count()).where(Membership.travel_group_id == travel_group.id))
    return _summary(travel_group, guide_name or "", count or 0)


def _summary(travel_group: TravelGroup, guide_name: str, tourist_count: int) -> TravelGroupSummary:
    """Build the summary of a travel group from the values already loaded."""
    return TravelGroupSummary(
        **TravelGroupRead.model_validate(travel_group).model_dump(),
        guide_name=guide_name,
        tourist_count=tourist_count,
    )


def guide_attends_travel_groups(db: Session, guide_id: int) -> bool:
    """Return whether the guide attends at least one travel group."""
    query = select(TravelGroup.id).where(TravelGroup.guide_id == guide_id).limit(1)
    return db.scalar(query) is not None


def get_travel_group(db: Session, travel_group_id: int) -> TravelGroup | None:
    """Return a travel group by id, or None if it doesn't exist."""
    return db.get(TravelGroup, travel_group_id)


def create_travel_group(db: Session, data: TravelGroupCreate) -> TravelGroup:
    """Create and persist a new travel group."""
    travel_group = TravelGroup(**data.model_dump())
    db.add(travel_group)
    db.commit()
    db.refresh(travel_group)
    return travel_group


def update_travel_group(
    db: Session, travel_group: TravelGroup, data: TravelGroupUpdate
) -> TravelGroup:
    """Apply partial updates to an existing travel group."""
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(travel_group, field, value)
    db.commit()
    db.refresh(travel_group)
    return travel_group


def delete_travel_group(db: Session, travel_group: TravelGroup) -> None:
    """Delete a travel group."""
    db.delete(travel_group)
    db.commit()
