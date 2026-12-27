"""SQLAlchemy 2.x database connection and session factory."""

from pathlib import Path
from typing import Generator

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from backend.core.config import get_settings


class Base(DeclarativeBase):
    pass


def build_engine(database_url: str = None):
    url = database_url or get_settings().database_url
    connect_args = {}
    if url.startswith("sqlite"):
        db_path = url.replace("sqlite:///", "")
        if db_path and db_path != ":memory:":
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        connect_args = {"check_same_thread": False}
    engine = create_engine(url, connect_args=connect_args, pool_pre_ping=True, future=True)
    if url.startswith("sqlite"):
        @event.listens_for(engine, "connect")
        def _set_sqlite_pragma(dbapi_connection, _):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()
    else:
        @event.listens_for(engine, "checkin")
        def _reset_pg_tenant_context(dbapi_connection, _connection_record):
            """Ensure pooled PostgreSQL connections never retain prior tenant GUC settings."""
            try:
                cursor = dbapi_connection.cursor()
                cursor.execute("RESET app.current_business_id; RESET app.current_user_id;")
                cursor.close()
                dbapi_connection.commit()
            except Exception:
                try:
                    dbapi_connection.rollback()
                except Exception:
                    pass
    return engine


_engine = None
_SessionLocal = None


def get_engine():
    global _engine, _SessionLocal
    if _engine is None:
        _engine = build_engine()
        _SessionLocal = sessionmaker(bind=_engine, autoflush=False, autocommit=False, expire_on_commit=False)
    return _engine


def init_db(database_url: str = None) -> None:
    """Create tables if they do not exist (used for local dev & tests; Alembic used in migrations)."""
    import backend.database.models  # noqa: F401
    eng = build_engine(database_url) if database_url else get_engine()
    Base.metadata.create_all(bind=eng)


def set_db_tenant_context(db: Session, business_id: str = None, user_id: str = None) -> None:
    """
    Establish transaction-scoped PostgreSQL RLS settings (SET LOCAL) and
    no-op safely on SQLite. Automatically clears at transaction end/rollback.
    """
    bind = db.get_bind()
    if bind is not None and bind.dialect.name == "postgresql":
        if user_id is not None:
            db.execute(text("SELECT set_config('app.current_user_id', :uid, true)"), {"uid": str(user_id)})
        if business_id is not None:
            db.execute(text("SELECT set_config('app.current_business_id', :bid, true)"), {"bid": str(business_id)})


def get_db() -> Generator[Session, None, None]:
    get_engine()
    db = _SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
