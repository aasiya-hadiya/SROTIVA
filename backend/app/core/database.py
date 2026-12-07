"""Database-independent SQLAlchemy engine and session management."""

from collections.abc import Generator
import logging

from sqlalchemy import Engine, create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)


class Base(DeclarativeBase):
    """Declarative base for all SROTIVA ORM entities."""


def normalize_database_url(url: str) -> str:
    """Normalize standard Postgres URLs to use the installed psycopg v3 driver."""
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://") :]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url[len("postgresql://") :]
    return url


def create_db_engine(settings: Settings | None = None) -> Engine:
    """Create a SQLAlchemy engine compatible with both PostgreSQL and local SQLite."""
    cfg = settings or get_settings()
    url = normalize_database_url(cfg.database_url)

    if cfg.app_env == "production" and cfg.is_sqlite:
        raise RuntimeError(
            "SQLite is only permitted for local development/testing. "
            "Configure a persistent PostgreSQL DATABASE_URL for production Cloud Run."
        )

    if cfg.is_sqlite:
        connect_args = {"check_same_thread": False, "timeout": 30}
        kwargs: dict = {"connect_args": connect_args}
        if ":memory:" in url:
            kwargs["poolclass"] = StaticPool
        engine = create_engine(url, echo=False, **kwargs)

        @event.listens_for(engine, "connect")
        def _enable_sqlite_foreign_keys(dbapi_connection, _connection_record) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA busy_timeout=5000")
            cursor.close()

        return engine

    return create_engine(
        url,
        echo=False,
        pool_pre_ping=True,
        pool_recycle=300,
        pool_size=5,
        max_overflow=10,
    )


_engine: Engine | None = None
_session_factory: sessionmaker[Session] | None = None


def get_engine() -> Engine:
    """Return the singleton SQLAlchemy engine, initializing it on first call."""
    global _engine
    if _engine is None:
        _engine = create_db_engine()
    return _engine


def get_session_factory() -> sessionmaker[Session]:
    """Return the singleton sessionmaker."""
    global _session_factory
    if _session_factory is None:
        _session_factory = sessionmaker(
            bind=get_engine(),
            autocommit=False,
            autoflush=False,
            expire_on_commit=False,
        )
    return _session_factory


def reset_db_engine() -> None:
    """Dispose and reset cached engine/session factory (useful for tests)."""
    global _engine, _session_factory
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _session_factory = None


def init_db(engine: Engine | None = None) -> None:
    """Create all schema tables on the target database."""
    target_engine = engine or get_engine()
    # Import entities so SQLAlchemy metadata is fully populated before create_all.
    from app.models import entities  # noqa: F401

    Base.metadata.create_all(bind=target_engine)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a scoped SQLAlchemy session."""
    session_local = get_session_factory()
    db = session_local()
    try:
        yield db
    finally:
        db.close()


def check_database_connectivity(db: Session) -> bool:
    """Verify live database connectivity without leaking connection secrets."""
    try:
        db.execute(text("SELECT 1"))
        return True
    except Exception as exc:  # pragma: no cover - defensive logging
        logger.warning("Database connectivity check failed: %s", exc)
        return False
