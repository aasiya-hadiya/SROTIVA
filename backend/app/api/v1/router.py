"""Top-level API v1 router."""

from fastapi import APIRouter

from app.api.v1 import (
    ai,
    analytics,
    audit,
    dashboard,
    health,
    inventory,
    procurement,
    transfers,
)

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health.router)
api_router.include_router(dashboard.router)
api_router.include_router(inventory.router)
api_router.include_router(analytics.router)
api_router.include_router(transfers.router)
api_router.include_router(procurement.router)
api_router.include_router(ai.router)
api_router.include_router(audit.router)
