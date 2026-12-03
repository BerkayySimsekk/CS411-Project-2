from collections.abc import Generator
import logging
import socket

from sqlalchemy import create_engine, event
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings

logger = logging.getLogger("hrm.database")


class Base(DeclarativeBase):
    """Declarative base shared across all HRM modules."""


def _is_tcp_port_open(host: str = "127.0.0.1", port: int = 5432) -> bool:
    try:
        with socket.create_connection((host, port), timeout=0.35):
            return True
    except OSError:
        return False


def _is_default_postgres_usable(postgres_url: str) -> bool:
    """Return True only if TCP port is open AND default HRM credentials can authenticate."""
    parsed = make_url(postgres_url)
    host = parsed.host or "127.0.0.1"
    port = parsed.port or 5432

    probe_host = "127.0.0.1" if host == "localhost" else host
    if not _is_tcp_port_open(probe_host, port):
        return False

    probe_engine = create_engine(
        postgres_url,
        connect_args={"connect_timeout": 2},
    )
    try:
        with probe_engine.connect() as conn:
            conn.exec_driver_sql("SELECT 1")
        return True
    except Exception as exc:
        logger.warning(
            "Port %s:%s is open, but default HRM PostgreSQL login failed (%s) — "
            "another PostgreSQL instance is likely running on port %s.",
            host,
            port,
            exc.__class__.__name__,
            port,
        )
        return False
    finally:
        probe_engine.dispose()


def resolve_database_url() -> str:
    settings = get_settings()
    if settings.DATABASE_URL:
        return settings.DATABASE_URL

    if _is_default_postgres_usable(settings.DEFAULT_POSTGRES_URL):
        logger.info("Connected to HRM PostgreSQL on localhost:5432 — using PostgreSQL.")
        return settings.DEFAULT_POSTGRES_URL

    if settings.AUTO_FALLBACK_SQLITE:
        sqlite_url = f"sqlite:///{settings.resolved_sqlite_path.as_posix()}"
        logger.info(
            "HRM PostgreSQL unavailable — falling back to SQLite (%s).",
            sqlite_url,
        )
        return sqlite_url

    return settings.DEFAULT_POSTGRES_URL


ACTIVE_DATABASE_URL = resolve_database_url()
_is_sqlite = ACTIVE_DATABASE_URL.startswith("sqlite")

engine = create_engine(
    ACTIVE_DATABASE_URL,
    connect_args={"check_same_thread": False} if _is_sqlite else {},
    pool_pre_ping=not _is_sqlite,
)

if _is_sqlite:

    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
