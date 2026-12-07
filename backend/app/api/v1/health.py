"""Health and readiness endpoints for SROTIVA."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.database import check_database_connectivity, get_db
from app.models.schemas import DatabaseHealthResponse, HealthResponse
from app.repositories.supply_chain_repo import SupplyChainRepository

router = APIRouter(prefix="/health", tags=["health"])


@router.get("", response_model=HealthResponse, summary="Application liveness check")
def get_health(settings: Settings = Depends(get_settings)) -> HealthResponse:
    """Return service status and non-sensitive configuration metadata."""
    return HealthResponse(
        status="ok",
        app_name=settings.app_name,
        tagline=settings.app_tagline,
        version=settings.app_version,
        environment=settings.app_env,
        region=settings.cloud_run_region,
        currency=settings.currency,
        is_simulated_dataset=True,
        gemini_configured=settings.gemini_configured,
        gemini_model=settings.gemini_model,
    )


@router.get("/db", response_model=DatabaseHealthResponse, summary="Database readiness check")
def get_database_health(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> DatabaseHealthResponse:
    """Check database connectivity and return simulated entity counts."""
    connected = check_database_connectivity(db)
    if not connected:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database connectivity check failed.",
        )

    repo = SupplyChainRepository(db)
    counts = repo.get_entity_counts()
    persistence_mode = "sqlite_local_only" if settings.is_sqlite else "postgresql"

    return DatabaseHealthResponse(
        status="ok",
        database_connected=True,
        persistence_mode=persistence_mode,
        is_simulated_dataset=True,
        counts=counts,
    )
