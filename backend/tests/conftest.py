"""Pytest fixtures using isolated in-memory SQLite for fast local verification."""

from collections.abc import Generator
import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

os.environ["APP_ENV"] = "test"
os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["GEMINI_API_KEY"] = ""

from app.core.config import get_settings
from app.core.database import get_session_factory, init_db, reset_db_engine
from app.main import create_app
from app.services.seed_service import seed_database_if_empty


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    """Provide a clean, seeded in-memory SQLite session per test."""
    get_settings.cache_clear()
    reset_db_engine()
    init_db()
    session_local = get_session_factory()
    with session_local() as session:
        seed_database_if_empty(session)
        yield session
    reset_db_engine()


@pytest.fixture()
def api_client() -> Generator[TestClient, None, None]:
    """Provide a FastAPI TestClient backed by a fresh seeded test database."""
    get_settings.cache_clear()
    reset_db_engine()
    app = create_app()
    with TestClient(app) as client:
        yield client
    reset_db_engine()
