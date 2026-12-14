"""User service."""

from sqlalchemy import exists, select
from sqlalchemy.orm import Session, selectinload

from app.core.security import hash_password
from app.db.base import Base
from app.models.user.admin import Admin
from app.models.user.guide import Guide
from app.models.user.operations_manager import OperationsManager
from app.models.user.tourist import Tourist
from app.models.user.user import User, UserRole
from app.schemas.user import RoleChange, UserCreate, UserUpdate

# The subtype row each role is stored in
SUBTYPE_MODELS = {
    UserRole.ADMIN: Admin,
    UserRole.GUIDE: Guide,
    UserRole.OPERATIONS_MANAGER: OperationsManager,
    UserRole.TOURIST: Tourist,
}


def list_users(db: Session) -> list[User]:
    """Return all users with every subtype row loaded.

    `User.role` looks at the four subtypes and the response lists each tourist's
    travel groups, so anything left out here would be fetched one user at a
    time (N+1).
    """
    stmt = select(User).options(
        selectinload(User.admin),
        selectinload(User.guide),
        selectinload(User.operations_manager),
        selectinload(User.tourist).selectinload(Tourist.travel_groups),
    )
    return list(db.scalars(stmt))


def get_user(db: Session, user_id: int) -> User | None:
    """Return a user by id, or None if it doesn't exist."""
    return db.get(User, user_id)


def get_user_by_email(db: Session, email: str) -> User | None:
    """Return a user by email, or None if it isn't registered."""
    return db.scalar(select(User).where(User.email == email))


def get_guide(db: Session, guide_id: int) -> Guide | None:
    """Return a guide by id, or None if the user doesn't exist or isn't a guide."""
    return db.get(Guide, guide_id)


def get_admin(db: Session, admin_id: int) -> Admin | None:
    """Return an admin by id, or None if the user doesn't exist or isn't an admin."""
    return db.get(Admin, admin_id)


def get_operations_manager(db: Session, manager_id: int) -> OperationsManager | None:
    """Return an operations manager by id, or None if the user doesn't exist or isn't one."""
    return db.get(OperationsManager, manager_id)


def get_tourist(db: Session, tourist_id: int) -> Tourist | None:
    """Return a tourist by id, or None if the user doesn't exist or isn't a tourist."""
    return db.get(Tourist, tourist_id)


def create_user(db: Session, data: UserCreate) -> User:
    """Create and persist a new user together with its subtype row."""
    user = User(
        name=data.name,
        email=data.email,
        password_hash=hash_password(data.password),
    )
    subtype_values = data.model_dump(exclude={"name", "email", "password", "role"})
    setattr(user, data.role.value, SUBTYPE_MODELS[data.role](**subtype_values))
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def foreign_subtypes(user: User, data: UserUpdate) -> list[str]:
    """Return the subtypes sent in the update that don't match the user's role."""
    return [
        name
        for name in ("guide", "tourist")
        if getattr(data, name) is not None and name != user.role
    ]


def update_user(db: Session, user: User, data: UserUpdate) -> User:
    """Apply partial updates to an existing user and its subtype row."""
    updates = data.model_dump(exclude_unset=True, exclude={"guide", "tourist"})
    password = updates.pop("password", None)

    for field, value in updates.items():
        setattr(user, field, value)

    subtype_data = getattr(data, user.role.value, None)

    if subtype_data is not None:
        subtype = getattr(user, user.role.value)

        for field, value in subtype_data.model_dump(exclude_unset=True, exclude_none=True).items():
            setattr(subtype, field, value)

    if password is not None:
        user.password_hash = hash_password(password)

    db.commit()
    db.refresh(user)
    return user


def delete_user(db: Session, user: User) -> None:
    """Delete a user and its subtype row."""
    db.delete(user)
    db.commit()


def role_dependencies(db: Session, user: User) -> list[str]:
    """Return the tables with rows that hang from the user's current subtype row.

    Every foreign key to that row counts, found in the metadata so a new table is covered
    too: removing the row would delete those rows (CASCADE) or fail (RESTRICT).
    """
    subtype_table = SUBTYPE_MODELS[user.role].__table__
    found = set()
    for table in Base.metadata.sorted_tables:
        for foreign_key in table.foreign_keys:
            if foreign_key.column.table is not subtype_table or table.name in found:
                continue
            if db.scalar(select(exists().where(foreign_key.parent == user.id))):
                found.add(table.name)
    return sorted(found)


def change_role(db: Session, user: User, data: RoleChange) -> User:
    """Swap the user's subtype row for the one of the new role; id, email and password stay."""
    subtype_values = data.model_dump(exclude={"role"})
    # Removing it from the relationship deletes the row (delete-orphan)
    setattr(user, user.role.value, None)
    db.flush()
    setattr(user, data.role.value, SUBTYPE_MODELS[data.role](**subtype_values))
    db.commit()
    db.refresh(user)
    return user
