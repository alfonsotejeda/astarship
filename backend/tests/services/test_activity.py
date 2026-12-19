"""Tests for the activity service."""

from datetime import time

import pytest
from sqlalchemy import event, func, select

from app.models.activity_duplicate_dismissal import ActivityDuplicateDismissal
from app.models.itinerary_composition import ItineraryComposition
from app.models.status import ReviewStatus
from app.models.user.user import User
from app.schemas.activity import ActivityCreate, ActivityRead, ActivityUpdate
from app.schemas.activity_type import ActivityTypeCreate
from app.schemas.attraction import AttractionCreate
from app.schemas.category import CategoryCreate
from app.schemas.user import GuideCreate
from app.services import activity as activity_service
from app.services import activity_type as activity_type_service
from app.services import attraction as attraction_service
from app.services import category as category_service
from app.services import user as user_service


@pytest.fixture
def refs(db_session):
    """Ids of the category, activity type, guide and attraction every activity needs."""
    category = category_service.create_category(db_session, CategoryCreate(name="Adventure"))
    activity_type = activity_type_service.create_activity_type(
        db_session, ActivityTypeCreate(code="HIKE", name="Hiking")
    )
    guide = user_service.create_user(
        db_session,
        GuideCreate(
            name="Gil", role="guide", email="gil@example.com", password="x", specialty="History"
        ),
    )
    attraction = attraction_service.create_attraction(
        db_session,
        AttractionCreate(
            name="Malecón", address="Av. del Puerto", latitude=23.14, longitude=-82.36
        ),
    )
    return {
        "category_id": category.id,
        "activity_type_code": activity_type.code,
        "guide_id": guide.id,
        "attraction_id": attraction.id,
    }


def _create(db_session, refs, name="Hiking", **overrides):
    fields = {"name": name, "effort_level": 3, "duration": 90, **refs, **overrides}
    guide_id = fields.pop("guide_id")
    return activity_service.create_activity(db_session, ActivityCreate(**fields), guide_id)


def test_create_activity_persists_it(db_session, refs):
    activity = _create(db_session, refs)

    assert activity.id is not None
    assert activity.name == "Hiking"
    assert activity.duration == 90
    assert activity.status is ReviewStatus.PENDING
    assert activity.creation_date is not None
    assert activity.category_id == refs["category_id"]
    assert activity.activity_type_code == refs["activity_type_code"]
    assert activity.guide_id == refs["guide_id"]
    assert activity.attraction_id == refs["attraction_id"]


@pytest.mark.parametrize(
    "field, value, message",
    [
        ("category_id", 999, "Category"),
        ("guide_id", 999, "Guide"),
        ("activity_type_code", "MISSING", "Activity Type"),
        ("attraction_id", 999, "Attraction"),
    ],
)
def test_create_activity_with_unknown_reference_raises(
    db_session, refs, admin_viewer, field, value, message
):
    with pytest.raises(LookupError, match=message):
        _create(db_session, refs, **{field: value})

    assert activity_service.list_activities(db_session, admin_viewer) == []


def test_create_activity_rejects_repeated_name_in_the_same_attraction(
    db_session, refs, admin_viewer
):
    _create(db_session, refs, name="Tour")

    with pytest.raises(ValueError, match="already exists"):
        _create(db_session, refs, name="Tour")

    assert len(activity_service.list_activities(db_session, admin_viewer)) == 1


def test_create_activity_allows_same_name_in_another_attraction(db_session, refs):
    other = attraction_service.create_attraction(
        db_session,
        AttractionCreate(name="Capitolio", address="Paseo", latitude=23.13, longitude=-82.36),
    )
    _create(db_session, refs, name="Tour")

    second = _create(db_session, refs, name="Tour", attraction_id=other.id)

    assert second.attraction_id == other.id


def test_get_activity_returns_none_when_missing(db_session):
    assert activity_service.get_activity(db_session, 999) is None


def test_update_activity_applies_partial_changes(db_session, refs):
    activity = _create(db_session, refs, name="Old", effort_level=1, duration=60)

    updated = activity_service.update_activity(db_session, activity, ActivityUpdate(name="New"))

    assert updated.name == "New"
    assert updated.effort_level == 1
    assert updated.duration == 60
    assert updated.category_id == refs["category_id"]


def test_update_activity_changes_duration(db_session, refs):
    activity = _create(db_session, refs, name="Tour", effort_level=1, duration=60)

    updated = activity_service.update_activity(db_session, activity, ActivityUpdate(duration=120))

    assert updated.duration == 120


def test_update_activity_can_move_it_to_another_category(db_session, refs):
    activity = _create(db_session, refs)
    other = category_service.create_category(db_session, CategoryCreate(name="Culture"))

    updated = activity_service.update_activity(
        db_session, activity, ActivityUpdate(category_id=other.id)
    )

    assert updated.category_id == other.id


def test_update_activity_with_unknown_category_raises(db_session, refs):
    activity = _create(db_session, refs)

    with pytest.raises(LookupError, match="Category"):
        activity_service.update_activity(db_session, activity, ActivityUpdate(category_id=999))

    assert activity.category_id == refs["category_id"]


def test_update_activity_can_move_it_to_another_attraction(db_session, refs):
    activity = _create(db_session, refs)
    other = attraction_service.create_attraction(
        db_session,
        AttractionCreate(name="Capitolio", address="Paseo", latitude=23.13, longitude=-82.36),
    )

    updated = activity_service.update_activity(
        db_session, activity, ActivityUpdate(attraction_id=other.id)
    )

    assert updated.attraction_id == other.id


def test_update_activity_with_unknown_attraction_raises(db_session, refs):
    activity = _create(db_session, refs)

    with pytest.raises(LookupError, match="Attraction"):
        activity_service.update_activity(db_session, activity, ActivityUpdate(attraction_id=999))

    assert activity.attraction_id == refs["attraction_id"]


def test_update_activity_rejects_name_taken_in_its_attraction(db_session, refs):
    _create(db_session, refs, name="Taken")
    activity = _create(db_session, refs, name="Free")

    with pytest.raises(ValueError, match="already exists"):
        activity_service.update_activity(db_session, activity, ActivityUpdate(name="Taken"))


def test_update_activity_keeping_its_own_name_is_allowed(db_session, refs):
    activity = _create(db_session, refs, name="Same")

    updated = activity_service.update_activity(
        db_session, activity, ActivityUpdate(name="Same", effort_level=5)
    )

    assert updated.effort_level == 5


def test_corrected_rejected_activity_goes_back_to_pending(db_session, refs):
    activity = _create(db_session, refs)
    activity.status = ReviewStatus.REJECTED
    db_session.commit()

    updated = activity_service.update_activity(db_session, activity, ActivityUpdate(duration=45))

    assert updated.status is ReviewStatus.PENDING


def test_update_activity_keeps_an_approved_activity_approved(db_session, refs):
    activity = _create(db_session, refs)
    activity.status = ReviewStatus.APPROVED
    db_session.commit()

    updated = activity_service.update_activity(db_session, activity, ActivityUpdate(duration=45))

    assert updated.status is ReviewStatus.APPROVED


def test_delete_activity_removes_it(db_session, refs):
    activity = _create(db_session, refs, name="Temp", effort_level=1, duration=60)

    activity_service.delete_activity(db_session, activity)

    assert activity_service.get_activity(db_session, activity.id) is None


def test_list_activities_filters_by_status(db_session, refs, admin_viewer):
    approved = _create(db_session, refs, name="A")
    _create(db_session, refs, name="B")
    approved.status = ReviewStatus.APPROVED
    db_session.commit()

    result = activity_service.list_activities(db_session, admin_viewer, ReviewStatus.APPROVED)

    assert [a.id for a in result] == [approved.id]


def test_activities_by_type_returns_only_that_type_ordered_by_name(db_session, refs, admin_viewer):
    _create(db_session, refs, name="Beta")
    _create(db_session, refs, name="Alpha")
    activity_type_service.create_activity_type(
        db_session, ActivityTypeCreate(code="MUSEUM", name="Museum")
    )
    _create(db_session, refs, name="Louvre", activity_type_code="MUSEUM")

    result = activity_service.activities_by_type(db_session, "HIKE", admin_viewer)

    assert [a.name for a in result] == ["Alpha", "Beta"]


def test_activities_by_type_raises_when_type_is_missing(db_session, admin_viewer):
    with pytest.raises(LookupError, match="Activity Type"):
        activity_service.activities_by_type(db_session, "MISSING", admin_viewer)


def _queries_to_read_activities(db_session, viewer) -> int:
    """Count the SQL queries of listing the activities as the API returns them."""
    engine = db_session.get_bind()
    queries = []

    def record(*args):
        queries.append(args[2])

    event.listen(engine, "before_cursor_execute", record)
    try:
        db_session.expire_all()  # forget what is loaded, as a new request would
        for activity in activity_service.list_activities(db_session, viewer):
            ActivityRead.model_validate(activity)
    finally:
        event.remove(engine, "before_cursor_execute", record)
    return len(queries)


def test_reading_activities_takes_the_same_queries_however_many_there_are(
    db_session, insert_activity, admin_viewer
):
    insert_activity("A")
    insert_activity("B")
    db_session.commit()
    with_two = _queries_to_read_activities(db_session, admin_viewer)

    insert_activity("C")
    insert_activity("D")
    db_session.commit()

    assert _queries_to_read_activities(db_session, admin_viewer) == with_two


def test_uses_counts_only_the_approved_itineraries_of_each_activity(
    db_session, rc2_data, admin_viewer
):
    db_session.expire_all()
    uses = {a.id: a.uses for a in activity_service.list_activities(db_session, admin_viewer)}

    # Peak is in three approved itineraries and one pending one, which does not count
    assert uses[rc2_data["peak_id"]] == 3
    assert uses[rc2_data["forest_id"]] == 2
    assert uses[rc2_data["river_id"]] == 2


# --- duplicated activities (RF-06, RN-03) --------------------------------------------------


def _make(db_session, refs, name, status=ReviewStatus.APPROVED, **overrides):
    """Store an activity and put it in the given status."""
    activity = _create(db_session, refs, name=name, **overrides)
    activity.status = status
    db_session.commit()
    return activity


def _other_attraction(db_session):
    return attraction_service.create_attraction(
        db_session,
        AttractionCreate(name="Capitolio", address="Paseo", latitude=23.13, longitude=-82.36),
    )


def _place(db_session, itinerary_id, activity_id, order=1):
    db_session.add(
        ItineraryComposition(
            itinerary_id=itinerary_id,
            activity_id=activity_id,
            order=order,
            day=1,
            start_time=time(9, 0),
        )
    )
    db_session.commit()


def test_normalize_name_ignores_case_accents_and_extra_spaces():
    assert activity_service.normalize_name("  Visita  al MUSEO ") == "visita al museo"
    assert activity_service.normalize_name("Paseo Ñandú á") == "paseo nandu a"


def test_name_similarity_is_one_when_names_only_differ_in_case_or_accents():
    assert activity_service.name_similarity("Visita al Museo", "visita  al museo") == 1.0
    assert activity_service.name_similarity("Cañón", "canon") == 1.0


def test_name_similarity_is_low_for_different_names():
    score = activity_service.name_similarity("Visita al museo", "Paseo en bote")

    assert score < activity_service.SIMILARITY_THRESHOLD


def test_find_similar_returns_the_activities_of_the_attraction_with_a_like_name(
    db_session, refs, admin_viewer
):
    similar = _make(db_session, refs, "Visita al museo")
    _make(db_session, refs, "Paseo en bote")

    result = activity_service.find_similar(
        db_session, "Visita al museo.", refs["attraction_id"], admin_viewer
    )

    assert [a.id for a in result] == [similar.id]


def test_find_similar_ignores_other_attractions(db_session, refs, admin_viewer):
    other = _other_attraction(db_session)
    _make(db_session, refs, "Visita al museo", attraction_id=other.id)

    result = activity_service.find_similar(
        db_session, "Visita al museo.", refs["attraction_id"], admin_viewer
    )

    assert result == []


def test_find_similar_can_exclude_the_activity_itself(db_session, refs, admin_viewer):
    own = _make(db_session, refs, "Visita al museo")

    result = activity_service.find_similar(
        db_session, own.name, refs["attraction_id"], admin_viewer, exclude_id=own.id
    )

    assert result == []


def test_find_similar_only_shows_what_the_viewer_can_see(db_session, refs, admin_viewer):
    olga = user_service.create_user(
        db_session,
        GuideCreate(
            name="Olga", role="guide", email="olga@example.com", password="x", specialty="Art"
        ),
    )
    _make(db_session, refs, "Visita al museo", ReviewStatus.PENDING, guide_id=olga.id)
    gil = db_session.get(User, refs["guide_id"])

    as_gil = activity_service.find_similar(
        db_session, "Visita al museo.", refs["attraction_id"], gil
    )
    as_admin = activity_service.find_similar(
        db_session, "Visita al museo.", refs["attraction_id"], admin_viewer
    )

    assert as_gil == []
    assert len(as_admin) == 1


def test_list_duplicate_pairs_orders_the_most_alike_first(db_session, refs):
    a = _make(db_session, refs, "Visita al museo")
    b = _make(db_session, refs, "Visita al museo.", ReviewStatus.PENDING)
    c = _make(db_session, refs, "Visita museo")
    _make(db_session, refs, "Paseo en bote")

    pairs = activity_service.list_duplicate_pairs(db_session)

    assert [(x.id, y.id) for x, y, _ in pairs] == [(a.id, b.id), (a.id, c.id), (b.id, c.id)]
    scores = [score for _, _, score in pairs]
    assert scores == sorted(scores, reverse=True)
    assert all(score >= activity_service.SIMILARITY_THRESHOLD for score in scores)


def test_list_duplicate_pairs_ignores_other_attractions_and_rejected_activities(
    db_session, refs
):
    other = _other_attraction(db_session)
    _make(db_session, refs, "Visita al museo")
    _make(db_session, refs, "Visita al museo.", attraction_id=other.id)
    _make(db_session, refs, "Visita al museo..", ReviewStatus.REJECTED)

    assert activity_service.list_duplicate_pairs(db_session) == []


def test_list_duplicate_pairs_leaves_out_the_dismissed_ones(db_session, refs):
    a = _make(db_session, refs, "Visita al museo")
    b = _make(db_session, refs, "Visita al museo.")
    activity_service.dismiss_pair(db_session, a.id, b.id)

    assert activity_service.list_duplicate_pairs(db_session) == []


def test_dismiss_pair_stores_the_ids_in_order_and_is_idempotent(db_session, refs):
    a = _make(db_session, refs, "Visita al museo")
    b = _make(db_session, refs, "Visita al museo.")

    activity_service.dismiss_pair(db_session, b.id, a.id)
    activity_service.dismiss_pair(db_session, a.id, b.id)

    stored = db_session.scalars(select(ActivityDuplicateDismissal)).all()
    assert [(d.first_activity_id, d.second_activity_id) for d in stored] == [(a.id, b.id)]


def test_dismiss_pair_rejects_the_same_activity_twice(db_session, refs):
    a = _make(db_session, refs, "Visita al museo")

    with pytest.raises(ValueError, match="two different"):
        activity_service.dismiss_pair(db_session, a.id, a.id)


def test_dismiss_pair_with_a_missing_activity_raises(db_session, refs):
    a = _make(db_session, refs, "Visita al museo")

    with pytest.raises(LookupError, match="Activity"):
        activity_service.dismiss_pair(db_session, a.id, 999)


def test_merge_moves_the_uses_and_deletes_the_other_activity(db_session, refs, itinerary_of):
    keep = _make(db_session, refs, "Visita al museo")
    drop = _make(db_session, refs, "Visita al museo.", ReviewStatus.PENDING)
    itinerary_id = itinerary_of(refs["guide_id"])
    _place(db_session, itinerary_id, drop.id)
    keep_id, drop_id = keep.id, drop.id

    result = activity_service.merge_activities(db_session, drop, keep)

    assert result.id == keep_id
    assert activity_service.get_activity(db_session, drop_id) is None
    assert db_session.get(ItineraryComposition, (itinerary_id, keep_id)) is not None
    assert db_session.get(ItineraryComposition, (itinerary_id, drop_id)) is None


def test_merge_removes_the_dismissed_pairs_of_the_deleted_activity(db_session, refs):
    keep = _make(db_session, refs, "Visita al museo")
    drop = _make(db_session, refs, "Visita al museo.")
    activity_service.dismiss_pair(db_session, keep.id, drop.id)

    activity_service.merge_activities(db_session, drop, keep)

    count = db_session.scalar(select(func.count()).select_from(ActivityDuplicateDismissal))
    assert count == 0


def test_merge_refuses_when_both_are_in_the_same_itinerary(db_session, refs, itinerary_of):
    keep = _make(db_session, refs, "Visita al museo")
    drop = _make(db_session, refs, "Visita al museo.")
    itinerary_id = itinerary_of(refs["guide_id"])
    _place(db_session, itinerary_id, keep.id, order=1)
    _place(db_session, itinerary_id, drop.id, order=2)
    drop_id = drop.id

    with pytest.raises(ValueError, match="itineraries"):
        activity_service.merge_activities(db_session, drop, keep)

    assert activity_service.get_activity(db_session, drop_id) is not None
    assert db_session.get(ItineraryComposition, (itinerary_id, drop_id)) is not None


def test_merge_refuses_to_merge_an_activity_into_itself(db_session, refs):
    activity = _make(db_session, refs, "Visita al museo")

    with pytest.raises(ValueError, match="itself"):
        activity_service.merge_activities(db_session, activity, activity)


def test_merge_refuses_activities_of_different_attractions(db_session, refs):
    other = _other_attraction(db_session)
    keep = _make(db_session, refs, "Visita al museo")
    drop = _make(db_session, refs, "Visita al museo.", attraction_id=other.id)

    with pytest.raises(ValueError, match="same attraction"):
        activity_service.merge_activities(db_session, drop, keep)


@pytest.mark.parametrize("status", [ReviewStatus.PENDING, ReviewStatus.REJECTED])
def test_merge_refuses_a_target_that_is_not_approved(db_session, refs, status):
    keep = _make(db_session, refs, "Visita al museo", status)
    drop = _make(db_session, refs, "Visita al museo.")

    with pytest.raises(ValueError, match="approved"):
        activity_service.merge_activities(db_session, drop, keep)
