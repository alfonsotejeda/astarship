"""City routes."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps.auth import require_admin
from app.db.session import get_db
from app.schemas.city import CityCreate, CityRead
from app.services import city as city_service

router = APIRouter(prefix="/cities", tags=["cities"])


@router.get("", response_model=list[CityRead])
def list_cities(db: Session = Depends(get_db)) -> list[CityRead]:
    """List every city, by name."""
    return city_service.list_cities(db)


@router.post(
    "",
    response_model=CityRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_admin)],
)
def create_city(data: CityCreate, db: Session = Depends(get_db)) -> CityRead:
    """Add a city; there is no renaming, so the destinations that copy its name stay right."""
    try:
        return city_service.create_city(db, data)
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(error)) from error
