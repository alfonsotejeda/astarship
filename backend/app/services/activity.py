"""Activity service."""

import unicodedata
from collections import defaultdict
from difflib import SequenceMatcher
from itertools import combinations

from sqlalchemy import ColumnElement, Select, or_, select, true, update
from sqlalchemy.orm import Session, selectinload

from app.models.activity import Activity
from app.models.activity_duplicate_dismissal import ActivityDuplicateDismissal
from app.models.activity_type import ActivityType
from app.models.activity_validation import ActivityValidation
from app.models.attraction import Attraction
from app.models.category import Category
from app.models.itinerary_composition import ItineraryComposition
from app.models.status import ReviewStatus
from app.models.user.admin import Admin
from app.models.user.guide import Guide
from app.models.user.user import User, UserRole
from app.schemas.activity import ActivityCreate, ActivityUpdate


def select_for_read() -> Select[tuple[Activity]]:
    """Return a SELECT of activities that also brings everything ActivityRead shows.

    Without it each activity would fetch its attraction, author and last reviewer in queries
    of its own (N+1). selectinload fetches each of them once for all the activities.
    """
    return select(Activity).options(
        selectinload(Activity.attraction),
        selectinload(Activity.guide).selectinload(Guide.user),
        selectinload(Activity.validations)
        .selectinload(ActivityValidation.admin)
        .selectinload(Admin.user),
    )


def visible_to(viewer: User) -> ColumnElement[bool]:
    """Return the SQL condition of the activities a user can see (RNF-10).

    Everyone sees the approved ones, a guide also their own in any status, an admin all of them.
    """
    if viewer.role is UserRole.ADMIN:
        return true()
    approved = Activity.status == ReviewStatus.APPROVED
    if viewer.role is UserRole.GUIDE:
        return or_(approved, Activity.guide_id == viewer.id)
    return approved


def validate_activity_data(
    db: Session,
    *,
    category_id: int | None = None,
    guide_id: int | None = None,
    activity_type_code: str | None = None,
    attraction_id: int | None = None,
) -> None:
    """Validate the activity data, ensuring referenced entities exist."""
    if category_id is not None and db.get(Category, category_id) is None:
        raise LookupError("Category does not exist.")
    if guide_id is not None and db.get(Guide, guide_id) is None:
        raise LookupError("Guide does not exist.")
    if activity_type_code is not None and db.get(ActivityType, activity_type_code) is None:
        raise LookupError("Activity Type does not exist")
    if attraction_id is not None and db.get(Attraction, attraction_id) is None:
        raise LookupError("Attraction does not exist.")


def validate_unique_name(
    db: Session, name: str, attraction_id: int, exclude_id: int | None = None
) -> None:
    """Raise ValueError if the attraction already has an activity  with this name (RN - 03)."""
    statement = select(Activity.id).where(
        Activity.name == name, Activity.attraction_id == attraction_id
    )
    if exclude_id is not None:
        statement = statement.where(Activity.id != exclude_id)
    if db.scalars(statement).first() is not None:
        raise ValueError("Activity name already exists in this attraction.")


def list_activities(
    db: Session, viewer: User, status: ReviewStatus | None = None
) -> list[Activity]:
    """Return the activities the user can see, optionally only those with the given status."""
    statement = select_for_read().where(visible_to(viewer))
    if status is not None:
        statement = statement.where(Activity.status == status)
    return list(db.scalars(statement))


def get_activity(db: Session, activity_id: int) -> Activity | None:
    """Return an activity by id, or None if it doesn't exist."""
    return db.get(Activity, activity_id)


def get_visible_activity(db: Session, activity_id: int, viewer: User) -> Activity | None:
    """Return an activity by id, or None if it doesn't exist or the user can't see it."""
    statement = select_for_read().where(Activity.id == activity_id, visible_to(viewer))
    return db.scalars(statement).first()


def create_activity(db: Session, data: ActivityCreate, guide_id: int) -> Activity:
    """Create and persist a new activity described by the given guide."""
    validate_activity_data(
        db,
        category_id=data.category_id,
        guide_id=guide_id,
        activity_type_code=data.activity_type_code,
        attraction_id=data.attraction_id,
    )

    validate_unique_name(db, data.name, data.attraction_id)
    activity = Activity(**data.model_dump(), guide_id=guide_id)
    db.add(activity)
    db.commit()
    db.refresh(activity)
    return activity


def update_activity(db: Session, activity: Activity, data: ActivityUpdate) -> Activity:
    """Apply partial updates to an existing activity."""
    changes = data.model_dump(exclude_unset=True)
    validate_activity_data(
        db,
        category_id=data.category_id,
        activity_type_code=data.activity_type_code,
        attraction_id=data.attraction_id,
    )
    if "name" in changes or "attraction_id" in changes:
        validate_unique_name(
            db,
            changes.get("name", activity.name),
            changes.get("attraction_id", activity.attraction_id),
            exclude_id=activity.id,
        )
    for field, value in changes.items():
        setattr(activity, field, value)
    # Once corrected, a rejected activity goes back to the administrator
    if activity.status is ReviewStatus.REJECTED:
        activity.status = ReviewStatus.PENDING
    db.commit()
    db.refresh(activity)
    return activity


def delete_activity(db: Session, activity: Activity) -> None:
    """Delete an activity."""
    db.delete(activity)
    db.commit()


def activities_by_type(db: Session, activity_type_code: str, viewer: User) -> list[Activity]:
    """Return the activities of a specific type that the user can see."""
    validate_activity_data(db, activity_type_code=activity_type_code)
    statement = (
        select_for_read()
        .where(Activity.activity_type_code == activity_type_code, visible_to(viewer))
        .order_by(Activity.name)
    )
    return list(db.scalars(statement))


SIMILARITY_THRESHOLD = 0.8

def normalize_name(name: str) -> str:
    """Lowercase the name, drop accents and collapse spaces, to compare it fairly."""
    descomposed = unicodedata.normalize("NFKD", name)
    without_accents = "".join(c for c in descomposed if not unicodedata.combining(c))
    return " ".join(without_accents.lower().split())


def name_similarity(first: str, second:str) -> float:
    """Return how alike two activity names are, from 0 to 1."""
    return SequenceMatcher(None, normalize_name(first), normalize_name(second)).ratio()


def find_similar(
        db: Session, name: str, attraction_id: int, viewer: User, exclude_id: int | None = None
) -> list[Activity]:
    """Return the activities of the attraction wih a similar name that the viewer can see."""
    stmt = select_for_read().where(
        Activity.attraction_id == attraction_id, visible_to(viewer)
    )

    if exclude_id is not None:
        stmt = stmt.where(Activity.id != exclude_id)

    return [
        activity 
        for activity in db.scalars(stmt)
        if name_similarity(name, activity.name) >= SIMILARITY_THRESHOLD
    ]


def list_duplicate_pairs(db: Session) -> list[tuple[Activity, Activity, float]]:
    """Return the suspicious pairs (same attraction, similar name) not yet dismissed.
    
    Reject activities are left out. The most alike pairs come first.
    """
    dismissed = {
        (first, second)
        for first, second in db.execute(
            select(
                ActivityDuplicateDismissal.first_activity_id,
                ActivityDuplicateDismissal.second_activity_id,
            )
        )
    }
    activities = db.scalars(
        select_for_read().where(Activity.status != ReviewStatus.REJECTED).order_by(Activity.id)
    ).all()
    by_attraction: dict[int, list[Activity]] = defaultdict(list)
    for activity in activities:
        by_attraction[activity.attraction_id].append(activity)
    pairs = []
    for group in by_attraction.values():
        for first, second in combinations(group, 2):
            if (first.id, second.id) in dismissed:
                continue
            score = name_similarity(first.name, second.name)
            if score >= SIMILARITY_THRESHOLD:
                pairs.append((first, second, score))
    return sorted(pairs, key= lambda pair: pair[2], reverse = True)


def dismiss_pair(db: Session, first_id: int, second_id: int) -> None:
    """Remember that the two activities are not duplicates. Doing it twice is harmless."""
    first_id, second_id = sorted((first_id, second_id))
    if first_id == second_id:
        raise ValueError("A pair needs two different activities.")
    if db.get(Activity, first_id) is None or db.get(Activity, second_id) is None:
        raise LookupError("Activity not found")
    if db.get(ActivityDuplicateDismissal, (first_id, second_id)) is None:
        db.add(ActivityDuplicateDismissal(first_activity_id = first_id,
                                          second_activity_id = second_id))
        db.commit()


def merge_activities(db: Session, source: Activity, target: Activity) -> Activity:
    """Move the uses of `source` in itineraries to `target` and delete`source`."""
    if source.id == target.id:
        raise ValueError("An activity cannot be merged into itself.")
    if source.attraction_id != target.attraction_id:
        raise ValueError("Only activities of the same attraction can be merged.")
    if target.status is not ReviewStatus.APPROVED:
        raise ValueError("An activity can only be merge into an approved one.")

    in_target = select(ItineraryComposition.itinerary_id).where(
        ItineraryComposition.activity_id == target.id
    )
    clashes = sorted(
        db.scalars(select(ItineraryComposition.itinerary_id).where(
            ItineraryComposition.activity_id == source.id,
            ItineraryComposition.itinerary_id.in_(in_target),
            )
        )
    )

    if clashes:
        raise ValueError(f"Both activities are in itineraries {clashes}; remove one of them there first.")

    db.execute(update(ItineraryComposition).where(ItineraryComposition.activity_id == source.id)
        .values(activity_id=target.id),
        execution_options={"synchronize_session": False},
        )
    db.expire_all()
    db.delete(source)
    db.commit()
    return target