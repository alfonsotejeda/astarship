"""Tests for the user service."""

from sqlalchemy import event

from app.models.user.admin import Admin
from app.models.user.tourist import Tourist
from app.models.user.user import UserRole
from app.schemas.user import (
    AdminCreate,
    GuideCreate,
    GuideUpdate,
    OperationsManagerCreate,
    TouristCreate,
    TouristUpdate,
    UserRead,
    UserUpdate,
)
from app.schemas.travel_group import TravelGroupCreate
from app.services import membership as membership_service
from app.services import travel_group as travel_group_service
from app.services import user as user_service


def _create_guide(db_session):
    return user_service.create_user(
        db_session,
        GuideCreate(
            name="Gil", role="guide", email="gil@example.com", password="x", specialty="History"
        ),
    )


def test_create_user_hashes_the_password(db_session):
    data = AdminCreate(name="Ada", role="admin", email="ada@example.com", password="s3cret")

    user = user_service.create_user(db_session, data)

    assert user.password_hash != "s3cret"


def test_create_user_creates_its_subtype_row(db_session):
    data = TouristCreate(name="Ada", role="tourist", email="ada@example.com", password="x", age=30)

    user = user_service.create_user(db_session, data)

    assert user.role == UserRole.TOURIST
    tourist = db_session.get(Tourist, user.id)
    assert tourist.age == 30
    assert tourist.travel_groups == []
    assert user.admin is None and user.guide is None and user.operations_manager is None


def test_get_user_returns_none_when_missing(db_session):
    assert user_service.get_user(db_session, 999) is None


def test_update_user_applies_partial_changes(db_session):
    user = user_service.create_user(
        db_session,
        AdminCreate(name="Old", role="admin", email="old@example.com", password="x"),
    )

    updated = user_service.update_user(db_session, user, UserUpdate(name="New"))

    assert updated.name == "New"
    assert updated.email == "old@example.com"


def test_update_user_changes_subtype_fields(db_session):
    user = _create_guide(db_session)

    updated = user_service.update_user(
        db_session, user, UserUpdate(guide=GuideUpdate(specialty="Nature"))
    )

    assert updated.guide.specialty == "Nature"


def test_update_user_ignores_null_subtype_fields(db_session):
    user = _create_guide(db_session)

    updated = user_service.update_user(
        db_session, user, UserUpdate(guide=GuideUpdate(specialty=None))
    )

    assert updated.guide.specialty == "History"


def test_foreign_subtypes_reports_other_roles(db_session):
    user = _create_guide(db_session)

    foreign = user_service.foreign_subtypes(
        user, UserUpdate(guide=GuideUpdate(), tourist=TouristUpdate(age=30))
    )

    assert foreign == ["tourist"]


def test_delete_user_removes_it_and_its_subtype(db_session):
    user = user_service.create_user(
        db_session,
        AdminCreate(name="Temp", role="admin", email="temp@example.com", password="x"),
    )

    user_service.delete_user(db_session, user)

    assert user_service.get_user(db_session, user.id) is None
    assert db_session.get(Admin, user.id) is None


def _add_users(db_session, prefix, guide_id, group_id):
    """Add one user of each role; the tourist joins the travel group."""
    user_service.create_user(
        db_session,
        AdminCreate(name="Ada", role="admin", email=f"{prefix}-admin@example.com", password="x"),
    )
    user_service.create_user(
        db_session,
        GuideCreate(
            name="Gil",
            role="guide",
            email=f"{prefix}-guide@example.com",
            password="x",
            specialty="History",
        ),
    )
    user_service.create_user(
        db_session,
        OperationsManagerCreate(
            name="Olga", role="operations_manager", email=f"{prefix}-boss@example.com", password="x"
        ),
    )
    tourist = user_service.create_user(
        db_session,
        TouristCreate(
            name="Tom", role="tourist", email=f"{prefix}-tourist@example.com", password="x", age=30
        ),
    )
    membership_service.create_membership(db_session, group_id, tourist.id)


def _queries_to_read_users(db_session) -> int:
    """Count the SQL queries of listing the users as the API returns them."""
    engine = db_session.get_bind()
    queries = []

    def record(*args):
        queries.append(args[2])

    event.listen(engine, "before_cursor_execute", record)
    try:
        db_session.expire_all()  # forget what is loaded, as a new request would
        for user in user_service.list_users(db_session):
            UserRead.model_validate(user)
    finally:
        event.remove(engine, "before_cursor_execute", record)
    return len(queries)


def test_reading_users_takes_the_same_queries_however_many_there_are(db_session):
    guide = _create_guide(db_session)
    group = travel_group_service.create_travel_group(
        db_session, TravelGroupCreate(name="Backpackers", guide_id=guide.id)
    )
    _add_users(db_session, "a", guide.id, group.id)
    with_five = _queries_to_read_users(db_session)

    _add_users(db_session, "b", guide.id, group.id)
    _add_users(db_session, "c", guide.id, group.id)

    assert _queries_to_read_users(db_session) == with_five
