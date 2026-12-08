"""Membership service."""

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.booking import Booking
from app.models.membership import Membership
from app.models.user.tourist import Tourist
from app.schemas.tourist import GroupTouristRead


def get_membership(db: Session, travel_group_id: int, tourist_id: int) -> Membership | None:
    """Return the membership of a tourist in a travel group, or None if it doesn't exist."""
    return db.get(Membership, (tourist_id, travel_group_id))


def create_membership(db: Session, travel_group_id: int, tourist_id: int) -> Membership:
    """Add a tourist to a travel group."""
    membership = Membership(tourist_id=tourist_id, travel_group_id=travel_group_id)
    db.add(membership)
    db.commit()
    db.refresh(membership)
    return membership


def delete_membership(db: Session, membership: Membership) -> None:
    """Remove a tourist from a travel group."""
    db.delete(membership)
    db.commit()


def list_tourist_ids(db: Session, travel_group_id: int) -> list[int]:
    """Return the ids of the tourists that belong to a travel group."""
    stmt = (
        select(Membership.tourist_id)
        .where(Membership.travel_group_id == travel_group_id)
        .order_by(Membership.tourist_id)
    )
    return list(db.scalars(stmt))


def list_group_tourists(db: Session, travel_group_id: int) -> list[GroupTouristRead]:
    """Return the tourists of a travel group with their packages and assigned itinerary."""
    stmt = (
        select(Tourist)
        .join(Membership, Membership.tourist_id == Tourist.id)
        .where(Membership.travel_group_id == travel_group_id)
        .options(
            selectinload(Tourist.user),
            selectinload(Tourist.bookings).selectinload(Booking.package),
            selectinload(Tourist.assignments),
        )
        .order_by(Tourist.id)
    )
    result: list[GroupTouristRead] = []
    for tourist in db.scalars(stmt):
        user = tourist.user
        packages = [
            {"id": booking.package_id, "name": booking.package.name}
            for booking in tourist.bookings
        ]
        itinerary_id: int | None = None
        if tourist.assignments:
            latest = max(tourist.assignments, key=lambda a: a.assignment_date)
            itinerary_id = latest.itinerary_id
        result.append(
            GroupTouristRead(
                id=user.id,
                name=user.name,
                email=user.email,
                age=tourist.age,
                packages=packages,
                itinerary_id=itinerary_id,
            )
        )
    return result