"""Package routes."""

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps.auth import get_current_user, require_admin
from app.db.session import get_db
from app.models.status import ReviewStatus
from app.models.user.user import User
from app.schemas.package import (
    PackageCategoriesUpdate,
    PackageCreate,
    PackageCreateRequest,
    PackageRead,
    PackageUpdate,
)
from app.schemas.user import TouristRead
from app.services import booking as booking_service
from app.services import package as package_service

router = APIRouter(prefix="/packages", tags=["packages"])


def _get_package_or_404(db: Session, package_id: int):
    """Return the package or raise a 404."""
    package = package_service.get_package(db, package_id)
    if package is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Package not found")
    return package


def _raise_conflict(db: Session, exc: Exception) -> None:
    """Raise a 409 for a (name, destination) collision.

    Rolls back only when the flush failed (IntegrityError); a ValueError
    from the pre-check leaves no pending state in the session.
    """
    if isinstance(exc, IntegrityError):
        db.rollback()
    conflict_detail = "Package with this name and destination already exists"
    raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=conflict_detail) from exc


@router.get("", response_model=list[PackageRead])
def list_packages(
    status: ReviewStatus | None = None,
    permission: Literal["generate_itinerary"] | None = None,
    db: Session = Depends(get_db),
    viewer: User = Depends(get_current_user),
) -> list[PackageRead]:
    """List the packages the user may see (RNF-10), optionally filtered.

    With `permission=generate_itinerary`, only those the user can generate itineraries for.
    """
    packages = package_service.list_packages(db, viewer, status, permission)
    return package_service.read_packages(db, packages, viewer)


@router.get(
    "/{package_id}/tourists",
    response_model=list[TouristRead],
    dependencies=[Depends(require_admin)],
)
def get_package_tourists(
    package_id: int,
    db: Session = Depends(get_db),
) -> list[TouristRead]:
    """List all tourists booked into a package (admin only)."""
    package = _get_package_or_404(db, package_id)
    return booking_service.get_tourists_for_package(db, package.id)


@router.get("/{package_id}", response_model=PackageRead)
def get_package(
    package_id: int, db: Session = Depends(get_db), viewer: User = Depends(get_current_user)
) -> PackageRead:
    """Get a package; one the user may not see (RNF-10) is a 404, as if it didn't exist."""
    package = package_service.get_visible_package(db, package_id, viewer)
    if package is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Package not found")
    return package_service.read_package(db, package, viewer)


@router.post("", response_model=PackageRead, status_code=status.HTTP_201_CREATED)
def create_package(
    data: PackageCreateRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> PackageRead:
    """Create a new package for the admin who asks; the name and destination pair must be unique."""
    try:
        package = package_service.create_package(
            db, PackageCreate(**data.model_dump(), admin_id=admin.id)
        )
    except LookupError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc
    except (ValueError, IntegrityError) as exc:
        _raise_conflict(db, exc)
    return package_service.read_package(db, package, admin)


@router.patch("/{package_id}", response_model=PackageRead)
def update_package(
    package_id: int,
    data: PackageUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> PackageRead:
    """Update an existing package; collisions on (name, destination) are rejected."""
    package = _get_package_or_404(db, package_id)
    try:
        package = package_service.update_package(db, package, data)
    except LookupError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc
    except (ValueError, IntegrityError) as exc:
        _raise_conflict(db, exc)
    return package_service.read_package(db, package, admin)


@router.put("/{package_id}/categories", response_model=PackageRead)
def set_package_categories(
    package_id: int,
    data: PackageCategoriesUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> PackageRead:
    """Replace the categories of a package; a validated package goes back to pending (RN-11)."""
    package = _get_package_or_404(db, package_id)
    try:
        package = package_service.set_package_categories(db, package, data)
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return package_service.read_package(db, package, admin)


@router.delete(
    "/{package_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(require_admin)]
)
def delete_package(package_id: int, db: Session = Depends(get_db)) -> None:
    """Delete a package."""
    package = _get_package_or_404(db, package_id)
    package_service.delete_package(db, package)
