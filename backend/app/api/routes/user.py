"""User routes."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps.auth import get_current_user, get_optional_user, require_admin
from app.api.deps.rules import forbid_acting_for_others
from app.db.session import get_db
from app.models.user.user import User, UserRole
from app.schemas.user import RoleChange, UserCreate, UserRead, UserUpdate
from app.services import activity_validation as activity_validation_service
from app.services import travel_group as travel_group_service
from app.services import user as user_service

router = APIRouter(prefix="/users", tags=["users"])


def _get_user_or_404(db: Session, user_id: int):
    """Return the user or raise a 404."""
    user = user_service.get_user(db, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return user


@router.get("", response_model=list[UserRead], dependencies=[Depends(require_admin)])
def list_users(db: Session = Depends(get_db)) -> list[UserRead]:
    """List all users; only an admin, because the list carries every email."""
    return user_service.list_users(db)


@router.get("/{user_id}", response_model=UserRead)
def get_user(
    user_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserRead:
    """Get a single user by id: an admin reads anyone, everyone else only themselves."""
    forbid_acting_for_others(current_user, user_id)
    return _get_user_or_404(db, user_id)


@router.post("", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def create_user(
    data: UserCreate,
    caller: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
) -> UserRead:
    """Create a user with the subtype of its role.

    Anyone can sign up as a tourist; every other role is created by an admin.
    """
    if data.role != UserRole.TOURIST:
        if caller is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Only an admin can create users with this role",
                headers={"WWW-Authenticate": "Bearer"},
            )
        if caller.role != UserRole.ADMIN:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only an admin can create users with this role",
            )
    if user_service.get_user_by_email(db, data.email) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Email already registered"
        )
    return user_service.create_user(db, data)


@router.patch("/{user_id}", response_model=UserRead)
def update_user(
    user_id: int,
    data: UserUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserRead:
    """Update an existing user; only the subtype of its role can be sent."""
    forbid_acting_for_others(current_user, user_id)
    user = _get_user_or_404(db, user_id)
    foreign = user_service.foreign_subtypes(user, data)
    if foreign:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"User with role {user.role} cannot update: {', '.join(foreign)}",
        )
    return user_service.update_user(db, user, data)


@router.put("/{user_id}/role", response_model=UserRead)
def change_user_role(
    user_id: int,
    data: RoleChange,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> UserRead:
    """Change a user's role, keeping its id, email and password.

    Refused when the user still has rows in its current role (bookings, groups, packages...),
    which would otherwise be deleted with it, and for the admin's own role, so the platform
    never runs out of admins.
    """
    user = _get_user_or_404(db, user_id)
    if user.id == admin.id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="You cannot change your own role"
        )
    if user.role == data.role:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=f"User is already {data.role}"
        )
    dependencies = user_service.role_dependencies(db, user)
    if dependencies:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"User still has {', '.join(dependencies)} as {user.role}",
        )
    return user_service.change_role(db, user, data)


@router.delete(
    "/{user_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(require_admin)]
)
def delete_user(user_id: int, db: Session = Depends(get_db)) -> None:
    """Delete a user unless it is a guide with groups or an admin with packages or validations."""
    user = _get_user_or_404(db, user_id)
    if user.guide is not None and travel_group_service.guide_attends_travel_groups(db, user.id):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Guide still attends travel groups"
        )
    if user.admin is not None and user.admin.packages:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Admin still generates packages"
        )
    if user.admin is not None and activity_validation_service.admin_has_validations(db, user.id):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Admin still has activity validations"
        )
    if user.guide is not None and user.guide.activities:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Guide still has activities"
        )
    user_service.delete_user(db, user)
