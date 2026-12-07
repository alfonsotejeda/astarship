"""Tests for the modification request service."""

from datetime import date, datetime, time

import pytest

from app.models.status import ItineraryStatus, ModificationRequestStatus
from app.schemas.assignment import AssignmentCreate
from app.schemas.authorization import AuthorizationUpsert
from app.schemas.itinerary import ItineraryCreate
from app.schemas.itinerary_composition import ItineraryCompositionCreate
from app.schemas.modification_request import (
    ModificationRequestAsk,
    ModificationRequestCreate,
    ModificationRequestUpdate,
)
from app.schemas.package import PackageCreate
from app.schemas.travel_group import TravelGroupCreate
from app.schemas.user import AdminCreate, GuideCreate, TouristCreate
from app.services import assignment as assignment_service
from app.services import authorization as authorization_service
from app.services import itinerary as itinerary_service
from app.services import itinerary_composition as composition_service
from app.services import membership as membership_service
from app.services import modification_request as modification_request_service
from app.services import package as package_service
from app.services import travel_group as travel_group_service
from app.services import user as user_service

ASSIGNMENT_DATE = date(2026, 3, 1)
OTHER_DATE = date(2026, 4, 1)


def _create_assignment(db_session, itinerary_owners, tourist_email="ada@example.com"):
    itinerary = itinerary_service.create_itinerary(
        db_session,
        ItineraryCreate(creation_date=date(2026, 1, 1), activity_count=2, **itinerary_owners),
    )
    tourist = user_service.create_user(
        db_session,
        TouristCreate(name="Ada", role="tourist", email=tourist_email, password="x", age=30),
    )
    admin = user_service.create_user(
        db_session,
        AdminCreate(name="Ana", role="admin", email=f"admin.{tourist_email}", password="x"),
    )
    return assignment_service.create_assignment(
        db_session,
        itinerary.id,
        tourist.id,
        AssignmentCreate(admin_id=admin.id, assignment_date=ASSIGNMENT_DATE),
    )


def _assign_again(db_session, assignment, assignment_date):
    """Assign the same itinerary to the same tourist on another date."""
    return assignment_service.create_assignment(
        db_session,
        assignment.itinerary_id,
        assignment.tourist_id,
        AssignmentCreate(admin_id=assignment.admin_id, assignment_date=assignment_date),
    )


def _create_guide(db_session, email="gus@example.com"):
    return user_service.create_user(
        db_session,
        GuideCreate(name="Gus", role="guide", email=email, password="x", specialty="history"),
    )


def _add_to_group(db_session, tourist_id, guide):
    travel_group = travel_group_service.create_travel_group(
        db_session, TravelGroupCreate(name="Group", guide_id=guide.id)
    )
    membership_service.create_membership(db_session, travel_group.id, tourist_id)


def _request(db_session, assignment, guide, **fields):
    fields.setdefault("assignment_date", assignment.assignment_date)
    return modification_request_service.create_modification_request(
        db_session,
        assignment.itinerary_id,
        assignment.tourist_id,
        guide.id,
        ModificationRequestCreate(description=fields.pop("description", "Swap it"), **fields),
    )


def test_create_modification_request_is_born_requested_now(db_session, itinerary_owners):
    assignment = _create_assignment(db_session, itinerary_owners)
    guide = _create_guide(db_session)
    before = datetime.now()

    modification_request = _request(db_session, assignment, guide, description="Swap the museum")

    assert modification_request.itinerary_id == assignment.itinerary_id
    assert modification_request.tourist_id == assignment.tourist_id
    assert modification_request.assignment_date == ASSIGNMENT_DATE
    assert modification_request.guide_id == guide.id
    assert modification_request.description == "Swap the museum"
    assert modification_request.status is ModificationRequestStatus.REQUESTED
    assert modification_request.result is None
    assert before <= modification_request.request_date <= datetime.now()


def test_create_modification_request_keeps_the_given_date(db_session, itinerary_owners):
    assignment = _create_assignment(db_session, itinerary_owners)
    guide = _create_guide(db_session)

    modification_request = _request(
        db_session, assignment, guide, request_date=datetime(2026, 5, 1, 10, 30)
    )

    assert modification_request.request_date == datetime(2026, 5, 1, 10, 30)


def test_the_same_tourist_can_request_several_changes_from_the_same_guide(
    db_session, itinerary_owners
):
    assignment = _create_assignment(db_session, itinerary_owners)
    guide = _create_guide(db_session)

    _request(db_session, assignment, guide, request_date=datetime(2026, 5, 1))
    _request(db_session, assignment, guide, request_date=datetime(2026, 5, 2))

    modification_requests = modification_request_service.list_modification_requests(
        db_session, assignment.itinerary_id, assignment.tourist_id, ASSIGNMENT_DATE
    )
    assert len(modification_requests) == 2


def test_get_modification_request_by_its_key(db_session, itinerary_owners):
    assignment = _create_assignment(db_session, itinerary_owners)
    guide = _create_guide(db_session)
    _request(db_session, assignment, guide, request_date=datetime(2026, 5, 1, 10, 30))

    modification_request = modification_request_service.get_modification_request(
        db_session,
        assignment.itinerary_id,
        assignment.tourist_id,
        ASSIGNMENT_DATE,
        guide.id,
        datetime(2026, 5, 1, 10, 30),
    )

    assert modification_request is not None


def test_get_modification_request_returns_none_for_another_assignment_date(
    db_session, itinerary_owners
):
    assignment = _create_assignment(db_session, itinerary_owners)
    guide = _create_guide(db_session)
    _request(db_session, assignment, guide, request_date=datetime(2026, 5, 1, 10, 30))

    assert (
        modification_request_service.get_modification_request(
            db_session,
            assignment.itinerary_id,
            assignment.tourist_id,
            OTHER_DATE,
            guide.id,
            datetime(2026, 5, 1, 10, 30),
        )
        is None
    )


def test_get_modification_request_returns_none_when_missing(db_session, itinerary_owners):
    assert (
        modification_request_service.get_modification_request(
            db_session, 999, 999, ASSIGNMENT_DATE, 999, datetime(2026, 5, 1)
        )
        is None
    )


def test_list_modification_requests_only_returns_the_assignment_ones(db_session, itinerary_owners):
    assignment = _create_assignment(db_session, itinerary_owners, "ada@example.com")
    other = _create_assignment(db_session, itinerary_owners, "bob@example.com")
    guide = _create_guide(db_session)
    _request(db_session, assignment, guide, request_date=datetime(2026, 5, 1))
    _request(db_session, assignment, guide, request_date=datetime(2026, 5, 2))
    _request(db_session, other, guide, request_date=datetime(2026, 5, 1))

    modification_requests = modification_request_service.list_modification_requests(
        db_session, assignment.itinerary_id, assignment.tourist_id, ASSIGNMENT_DATE
    )

    assert {r.request_date for r in modification_requests} == {
        datetime(2026, 5, 1),
        datetime(2026, 5, 2),
    }


def test_list_modification_requests_only_returns_the_ones_of_that_assignment_date(
    db_session, itinerary_owners
):
    assignment = _create_assignment(db_session, itinerary_owners)
    other = _assign_again(db_session, assignment, OTHER_DATE)
    guide = _create_guide(db_session)
    _request(db_session, assignment, guide, request_date=datetime(2026, 5, 1))
    _request(db_session, other, guide, request_date=datetime(2026, 5, 2))

    modification_requests = modification_request_service.list_modification_requests(
        db_session, assignment.itinerary_id, assignment.tourist_id, ASSIGNMENT_DATE
    )

    assert [r.request_date for r in modification_requests] == [datetime(2026, 5, 1)]


def test_list_guide_modification_requests_only_returns_the_guide_ones(db_session, itinerary_owners):
    assignment = _create_assignment(db_session, itinerary_owners)
    gus = _create_guide(db_session, "gus@example.com")
    eva = _create_guide(db_session, "eva@example.com")
    _request(db_session, assignment, gus, request_date=datetime(2026, 5, 1))
    _request(db_session, assignment, eva, request_date=datetime(2026, 5, 2))

    modification_requests = modification_request_service.list_guide_modification_requests(
        db_session, gus.id
    )

    assert [r.request_date for r in modification_requests] == [datetime(2026, 5, 1)]


def test_default_guide_is_the_travel_group_one(db_session, itinerary_owners):
    assignment = _create_assignment(db_session, itinerary_owners)
    guide = _create_guide(db_session)
    _add_to_group(db_session, assignment.tourist_id, guide)
    _add_to_group(db_session, assignment.tourist_id, guide)

    assert modification_request_service.default_guide_id(db_session, assignment.tourist_id) == (
        guide.id
    )


def test_default_guide_is_none_without_travel_group(db_session, itinerary_owners):
    assignment = _create_assignment(db_session, itinerary_owners)

    assert modification_request_service.default_guide_id(db_session, assignment.tourist_id) is None


def test_default_guide_is_none_when_groups_have_different_guides(db_session, itinerary_owners):
    assignment = _create_assignment(db_session, itinerary_owners)
    _add_to_group(db_session, assignment.tourist_id, _create_guide(db_session, "gus@example.com"))
    _add_to_group(db_session, assignment.tourist_id, _create_guide(db_session, "eva@example.com"))

    assert modification_request_service.default_guide_id(db_session, assignment.tourist_id) is None


def test_update_modification_request_resolves_it(db_session, itinerary_owners):
    assignment = _create_assignment(db_session, itinerary_owners)
    guide = _create_guide(db_session)
    modification_request = _request(db_session, assignment, guide)

    modification_request_service.update_modification_request(
        db_session,
        modification_request,
        ModificationRequestUpdate(status=ModificationRequestStatus.RESOLVED, result="Swapped"),
    )

    assert modification_request.status is ModificationRequestStatus.RESOLVED
    assert modification_request.result == "Swapped"
    assert modification_request.description == "Swap it"


def test_delete_modification_request_removes_it(db_session, itinerary_owners):
    assignment = _create_assignment(db_session, itinerary_owners)
    guide = _create_guide(db_session)
    modification_request = _request(db_session, assignment, guide)

    modification_request_service.delete_modification_request(db_session, modification_request)

    assert (
        modification_request_service.list_modification_requests(
            db_session, assignment.itinerary_id, assignment.tourist_id, ASSIGNMENT_DATE
        )
        == []
    )


def test_deleting_the_assignment_removes_its_modification_requests(db_session, itinerary_owners):
    assignment = _create_assignment(db_session, itinerary_owners)
    guide = _create_guide(db_session)
    _request(db_session, assignment, guide)

    assignment_service.delete_assignment(db_session, assignment)

    assert modification_request_service.list_guide_modification_requests(db_session, guide.id) == []


def test_deleting_one_assignment_date_keeps_the_requests_of_the_other(db_session, itinerary_owners):
    assignment = _create_assignment(db_session, itinerary_owners)
    other = _assign_again(db_session, assignment, OTHER_DATE)
    guide = _create_guide(db_session)
    _request(db_session, assignment, guide, request_date=datetime(2026, 5, 1))
    _request(db_session, other, guide, request_date=datetime(2026, 5, 2))

    assignment_service.delete_assignment(db_session, assignment)

    remaining = modification_request_service.list_guide_modification_requests(db_session, guide.id)
    assert [r.assignment_date for r in remaining] == [OTHER_DATE]


def test_deleting_the_guide_removes_its_modification_requests(db_session, itinerary_owners):
    assignment = _create_assignment(db_session, itinerary_owners)
    guide = _create_guide(db_session)
    _request(db_session, assignment, guide)

    user_service.delete_user(db_session, guide)

    assert (
        modification_request_service.list_modification_requests(
            db_session, assignment.itinerary_id, assignment.tourist_id, ASSIGNMENT_DATE
        )
        == []
    )


# Top-level requests API (tourist and guide screens)


def _add_activity(db_session, itinerary_id, activity, order=1):
    composition_service.create_composition(
        db_session,
        itinerary_id,
        activity.id,
        ItineraryCompositionCreate(order=order, day=1, start_time=time(9, 0)),
    )


def _ask(assignment, description="Swap it", activity_ids=None, support_guide_id=None):
    return ModificationRequestAsk(
        itinerary_id=assignment.itinerary_id,
        activity_ids=activity_ids or [],
        description=description,
        support_guide_id=support_guide_id,
    )


def test_create_for_tourist_keeps_the_assigned_guide_and_activities(
    db_session, itinerary_owners, insert_activity
):
    assignment = _create_assignment(db_session, itinerary_owners)
    activity = insert_activity("Museum")
    _add_activity(db_session, assignment.itinerary_id, activity)

    modification_request = modification_request_service.create_for_tourist(
        db_session, assignment.tourist_id, _ask(assignment, activity_ids=[activity.id])
    )

    assert modification_request.guide_id == itinerary_owners["guide_id"]
    assert modification_request.support_guide_id is None
    assert [item.name for item in modification_request.activities] == ["Museum"]
    assert modification_request.request_date <= datetime.now()


def test_create_for_tourist_uses_the_support_guide_as_handler(
    db_session, itinerary_owners, insert_activity
):
    assignment = _create_assignment(db_session, itinerary_owners)
    activity = insert_activity("Museum")
    _add_activity(db_session, assignment.itinerary_id, activity)
    support = _create_guide(db_session, "eva@example.com")

    modification_request = modification_request_service.create_for_tourist(
        db_session,
        assignment.tourist_id,
        _ask(assignment, activity_ids=[activity.id], support_guide_id=support.id),
    )

    assert modification_request.guide_id == support.id
    assert modification_request.support_guide_id == support.id


def test_create_for_tourist_rejects_an_activity_outside_the_itinerary(
    db_session, itinerary_owners, insert_activity
):
    assignment = _create_assignment(db_session, itinerary_owners)
    outside = insert_activity("Outside")

    with pytest.raises(ValueError, match="does not belong"):
        modification_request_service.create_for_tourist(
            db_session, assignment.tourist_id, _ask(assignment, activity_ids=[outside.id])
        )


def test_create_for_tourist_rejects_the_assigned_guide_as_support(
    db_session, itinerary_owners
):
    assignment = _create_assignment(db_session, itinerary_owners)

    with pytest.raises(ValueError, match="different"):
        modification_request_service.create_for_tourist(
            db_session,
            assignment.tourist_id,
            _ask(assignment, support_guide_id=itinerary_owners["guide_id"]),
        )


def test_create_for_tourist_requires_an_assignment(db_session, itinerary_owners):
    itinerary_id = itinerary_service.create_itinerary(
        db_session,
        ItineraryCreate(creation_date=date(2026, 1, 1), activity_count=1, **itinerary_owners),
    ).id
    tourist = user_service.create_user(
        db_session,
        TouristCreate(name="Ada", role="tourist", email="ada@example.com", password="x", age=30),
    )

    with pytest.raises(LookupError, match="Assignment"):
        modification_request_service.create_for_tourist(
            db_session,
            tourist.id,
            ModificationRequestAsk(itinerary_id=itinerary_id, description="Swap it"),
        )


def test_list_requests_for_tourist_only_returns_their_own(db_session, itinerary_owners):
    ada = _create_assignment(db_session, itinerary_owners, "ada@example.com")
    bob = _create_assignment(db_session, itinerary_owners, "bob@example.com")
    guide = _create_guide(db_session)
    _request(db_session, ada, guide, request_date=datetime(2026, 5, 1))
    _request(db_session, bob, guide, request_date=datetime(2026, 5, 2))

    tourist = user_service.get_user(db_session, ada.tourist_id)
    requests = modification_request_service.list_requests_for_user(db_session, tourist)

    assert [item.tourist_id for item in requests] == [ada.tourist_id]


def test_list_requests_for_guide_includes_assigned_and_support(db_session, itinerary_owners):
    assignment = _create_assignment(db_session, itinerary_owners)
    support = _create_guide(db_session, "eva@example.com")
    other = _create_guide(db_session, "gus@example.com")
    _request(db_session, assignment, other, request_date=datetime(2026, 5, 1))
    modification_request_service.create_for_tourist(
        db_session,
        assignment.tourist_id,
        _ask(assignment, support_guide_id=support.id),
    )

    assigned_guide = user_service.get_user(db_session, itinerary_owners["guide_id"])
    support_guide = user_service.get_user(db_session, support.id)

    assert len(modification_request_service.list_requests_for_user(db_session, assigned_guide)) == 2
    assert len(modification_request_service.list_requests_for_user(db_session, support_guide)) == 1


def test_list_requests_for_other_roles_raises(db_session):
    admin = user_service.create_user(
        db_session,
        AdminCreate(name="Ana", role="admin", email="ana@example.com", password="x"),
    )

    with pytest.raises(PermissionError):
        modification_request_service.list_requests_for_user(db_session, admin)


def test_update_for_guide_resolves_and_records_the_replacement(
    db_session, itinerary_owners, insert_activity, create_itinerary
):
    assignment = _create_assignment(db_session, itinerary_owners)
    activity = insert_activity("Museum")
    _add_activity(db_session, assignment.itinerary_id, activity)
    replacement_id = create_itinerary(status=ItineraryStatus.APPROVED)
    modification_request = modification_request_service.create_for_tourist(
        db_session, assignment.tourist_id, _ask(assignment, activity_ids=[activity.id])
    )

    updated = modification_request_service.update_for_guide(
        db_session,
        modification_request,
        itinerary_owners["guide_id"],
        ModificationRequestUpdate(
            status=ModificationRequestStatus.RESOLVED,
            result="Moved to day 2",
            new_itinerary_id=replacement_id,
        ),
    )

    assert updated.status is ModificationRequestStatus.RESOLVED
    assert updated.result == "Moved to day 2"
    assert updated.new_itinerary_id == replacement_id


def test_update_for_guide_requires_the_result_before_closing(db_session, itinerary_owners):
    assignment = _create_assignment(db_session, itinerary_owners)
    modification_request = modification_request_service.create_for_tourist(
        db_session, assignment.tourist_id, _ask(assignment)
    )

    with pytest.raises(ValueError, match="result"):
        modification_request_service.update_for_guide(
            db_session,
            modification_request,
            itinerary_owners["guide_id"],
            ModificationRequestUpdate(status=ModificationRequestStatus.RESOLVED),
        )


def test_update_for_another_guide_is_forbidden(db_session, itinerary_owners):
    assignment = _create_assignment(db_session, itinerary_owners)
    modification_request = modification_request_service.create_for_tourist(
        db_session, assignment.tourist_id, _ask(assignment)
    )
    other = _create_guide(db_session, "eva@example.com")

    with pytest.raises(PermissionError):
        modification_request_service.update_for_guide(
            db_session,
            modification_request,
            other.id,
            ModificationRequestUpdate(status=ModificationRequestStatus.IN_PROGRESS),
        )


def test_update_a_closed_request_raises_conflict(db_session, itinerary_owners):
    assignment = _create_assignment(db_session, itinerary_owners)
    modification_request = modification_request_service.create_for_tourist(
        db_session, assignment.tourist_id, _ask(assignment)
    )
    modification_request_service.update_for_guide(
        db_session,
        modification_request,
        itinerary_owners["guide_id"],
        ModificationRequestUpdate(
            status=ModificationRequestStatus.DENIED, result="Not possible"
        ),
    )

    with pytest.raises(modification_request_service.ModificationRequestConflict):
        modification_request_service.update_for_guide(
            db_session,
            modification_request,
            itinerary_owners["guide_id"],
            ModificationRequestUpdate(status=ModificationRequestStatus.IN_PROGRESS),
        )


def test_update_rejects_a_replacement_of_another_package(
    db_session, itinerary_owners
):
    assignment = _create_assignment(db_session, itinerary_owners)
    modification_request = modification_request_service.create_for_tourist(
        db_session, assignment.tourist_id, _ask(assignment)
    )
    admin_id = package_service.get_package(
        db_session, itinerary_owners["package_id"]
    ).admin_id
    other_package = package_service.create_package(
        db_session, PackageCreate(name="Other", destination="Cusco", admin_id=admin_id)
    ).id
    other_guide = user_service.create_user(
        db_session,
        GuideCreate(
            name="Other",
            role="guide",
            email="other@example.com",
            password="x",
            specialty="History",
        ),
    )
    authorization_service.create_authorization(
        db_session, other_package, other_guide.id, AuthorizationUpsert(can_generate=True)
    )
    replacement = itinerary_service.create_itinerary(
        db_session,
        ItineraryCreate(
            creation_date=date(2026, 1, 1),
            activity_count=1,
            package_id=other_package,
            guide_id=other_guide.id,
        ),
    )
    replacement.status = ItineraryStatus.APPROVED
    db_session.commit()

    with pytest.raises(ValueError, match="same package"):
        modification_request_service.update_for_guide(
            db_session,
            modification_request,
            itinerary_owners["guide_id"],
            ModificationRequestUpdate(
                status=ModificationRequestStatus.RESOLVED,
                result="Changed",
                new_itinerary_id=replacement.id,
            ),
        )


def test_to_detail_returns_the_names_the_screen_shows(
    db_session, itinerary_owners, insert_activity
):
    assignment = _create_assignment(db_session, itinerary_owners)
    activity = insert_activity("Museum")
    _add_activity(db_session, assignment.itinerary_id, activity)
    guide = _create_guide(db_session)
    _add_to_group(db_session, assignment.tourist_id, guide)
    modification_request = modification_request_service.create_for_tourist(
        db_session, assignment.tourist_id, _ask(assignment, activity_ids=[activity.id])
    )

    detail = modification_request_service.to_detail(
        db_session, modification_request, itinerary_owners["guide_id"]
    )

    assert detail.package_name == "Andes"
    assert detail.tourist_name == "Ada"
    assert detail.group_name == "Group"
    assert detail.guide_name == "Gil"
    assert detail.support_guide_name is None
    assert detail.activity_names == ["Museum"]
    assert detail.is_support is False


def test_to_detail_marks_the_request_as_support_for_the_extra_guide(
    db_session, itinerary_owners
):
    assignment = _create_assignment(db_session, itinerary_owners)
    support = _create_guide(db_session, "eva@example.com")
    modification_request = modification_request_service.create_for_tourist(
        db_session, assignment.tourist_id, _ask(assignment, support_guide_id=support.id)
    )

    support_detail = modification_request_service.to_detail(
        db_session, modification_request, support.id
    )
    assigned_detail = modification_request_service.to_detail(
        db_session, modification_request, itinerary_owners["guide_id"]
    )

    assert support_detail.support_guide_name == "Gus"
    assert support_detail.is_support is True
    assert assigned_detail.is_support is False


def test_list_support_guides_returns_the_other_authorized_guides(
    db_session, itinerary_owners
):
    assignment = _create_assignment(db_session, itinerary_owners)
    support = _create_guide(db_session, "eva@example.com")
    authorization_service.create_authorization(
        db_session, itinerary_owners["package_id"], support.id, AuthorizationUpsert()
    )

    guides = modification_request_service.list_support_guides(
        db_session, assignment.tourist_id, assignment.itinerary_id
    )

    assert guides == [
        modification_request_service.SupportGuideRead(
            id=support.id, name="Gus", specialty="history"
        )
    ]


def test_list_support_guides_requires_the_assignment(db_session, itinerary_owners):
    tourist = user_service.create_user(
        db_session,
        TouristCreate(name="Ada", role="tourist", email="ada@example.com", password="x", age=30),
    )

    with pytest.raises(LookupError, match="Assignment"):
        modification_request_service.list_support_guides(db_session, tourist.id, 999)
