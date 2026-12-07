"""FastAPI application entrypoint for SROTIVA."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
import logging
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.database import get_session_factory, init_db
from app.services.exceptions import ConflictError, NotFoundError, ValidationError
from app.services.seed_service import seed_database_if_empty

settings = get_settings()
logging.basicConfig(level=getattr(logging, settings.log_level.upper(), logging.INFO))
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Initialize database schema and seed simulated data if empty."""
    cfg = get_settings()
    init_db()
    if cfg.auto_seed_on_startup:
        session_local = get_session_factory()
        with session_local() as db:
            seed_database_if_empty(db)
    yield


def create_app() -> FastAPI:
    """Construct and configure the FastAPI application."""
    cfg = get_settings()
    application = FastAPI(
        title=f"{cfg.app_name} API",
        description=f"{cfg.app_tagline} (Simulated Healthcare Supply-Chain Platform)",
        version=cfg.app_version,
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origin_list,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization"],
    )

    @application.exception_handler(NotFoundError)
    async def _not_found_handler(_request: Request, exc: NotFoundError) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @application.exception_handler(ValidationError)
    async def _validation_handler(_request: Request, exc: ValidationError) -> JSONResponse:
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @application.exception_handler(ConflictError)
    async def _conflict_handler(_request: Request, exc: ConflictError) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    application.include_router(api_router)

    # Serve built frontend SPA in unified Cloud Run container deployments when available.
    dist_candidates: list[Path] = []
    if cfg.frontend_dist_dir:
        dist_candidates.append(Path(cfg.frontend_dist_dir))
    repo_root = Path(__file__).resolve().parents[2]
    dist_candidates.extend([repo_root / "static", repo_root.parent / "frontend" / "dist"])

    dist_root = next((p.resolve() for p in dist_candidates if (p / "index.html").is_file()), None)
    if dist_root is not None:
        assets_dir = dist_root / "assets"
        if assets_dir.is_dir():
            application.mount("/assets", StaticFiles(directory=str(assets_dir)), name="frontend-assets")

        @application.get("/{full_path:path}", include_in_schema=False)
        async def _serve_spa(full_path: str):
            if full_path.startswith("api/"):
                raise HTTPException(status_code=404, detail="API route not found")
            if full_path:
                candidate = (dist_root / full_path).resolve()
                if candidate.is_relative_to(dist_root) and candidate.is_file():
                    return FileResponse(candidate)
            return FileResponse(dist_root / "index.html")

    return application


app = create_app()
