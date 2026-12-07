"""Phase 5 tests: Cloud Run packaging, Postgres URL normalization, and SPA serving."""

from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.database import normalize_database_url, reset_db_engine
from app.main import create_app


def test_postgres_url_normalization_for_cloud_run_providers() -> None:
    assert (
        normalize_database_url("postgres://user:pass@host:5432/db")
        == "postgresql+psycopg://user:pass@host:5432/db"
    )
    assert (
        normalize_database_url("postgresql://user:pass@host:5432/db?sslmode=require")
        == "postgresql+psycopg://user:pass@host:5432/db?sslmode=require"
    )
    assert (
        normalize_database_url("sqlite:///./srotiva_local.db")
        == "sqlite:///./srotiva_local.db"
    )


def test_unified_spa_static_serving_and_api_404(tmp_path: Path, monkeypatch) -> None:
    dist_dir = tmp_path / "dist"
    assets_dir = dist_dir / "assets"
    assets_dir.mkdir(parents=True)
    (dist_dir / "index.html").write_text("<html><body>SROTIVA SPA</body></html>", encoding="utf-8")
    (assets_dir / "app.js").write_text("console.log('ok');", encoding="utf-8")

    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DATABASE_URL", "sqlite:///:memory:")
    monkeypatch.setenv("FRONTEND_DIST_DIR", str(dist_dir))
    get_settings.cache_clear()
    reset_db_engine()

    app = create_app()
    with TestClient(app) as client:
        root_res = client.get("/")
        assert root_res.status_code == 200
        assert "SROTIVA SPA" in root_res.text

        asset_res = client.get("/assets/app.js")
        assert asset_res.status_code == 200

        health_res = client.get("/api/v1/health")
        assert health_res.status_code == 200

        missing_api = client.get("/api/v1/does-not-exist")
        assert missing_api.status_code == 404

    reset_db_engine()
    get_settings.cache_clear()
