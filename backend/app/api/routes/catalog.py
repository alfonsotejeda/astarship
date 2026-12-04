"""Catalog routes for the tourist-facing package catalogue (RN-09)."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.catalog import CatalogPackage, CatalogPackageDetail
from app.services import catalog as catalog_service

router = APIRouter(prefix="/catalog", tags=["catalog"])


@router.get("/packages", response_model=list[CatalogPackage])
def list_catalog_packages(db: Session = Depends(get_db)) -> list[CatalogPackage]:
    """List the approved packages that have at least one approved itinerary (RN-09)."""
    return catalog_service.list_catalog_packages(db)


@router.get("/packages/{package_id}", response_model=CatalogPackageDetail)
def get_catalog_package(
    package_id: int, db: Session = Depends(get_db)
) -> CatalogPackageDetail:
    """Get an offered package with its approved itineraries and attractions."""
    package = catalog_service.get_catalog_package(db, package_id)
    if package is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Package not available"
        )
    return package
