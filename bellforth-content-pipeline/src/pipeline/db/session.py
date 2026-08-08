"""Database engine and session factory.

Reads ``DATABASE_URL`` from :data:`pipeline.config.settings`. Works against
either PostgreSQL (production/staging) or SQLite (local fallback) since all
models use the dialect-agnostic :class:`~pipeline.db.models.GUID` type.
"""

from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from pipeline.config import settings
from pipeline.db.models import Base


def _make_engine(database_url: str | None = None) -> Engine:
    url = database_url or settings.database_url
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    return create_engine(url, connect_args=connect_args, future=True)


engine: Engine = _make_engine()
SessionLocal: sessionmaker[Session] = sessionmaker(
    bind=engine, autoflush=False, expire_on_commit=False, future=True
)


def init_db(engine_: Engine | None = None) -> None:
    """Create all tables on the given (or default) engine.

    Intended for local SQLite / test setup and for ``pipeline init-db``.
    In PostgreSQL environments prefer running Alembic migrations instead so
    schema history is tracked.
    """
    Base.metadata.create_all(bind=engine_ or engine)


@contextmanager
def get_session() -> Iterator[Session]:
    """Yield a transactional session; commits on success, rolls back on error.

    Usage::

        with get_session() as session:
            session.add(obj)
    """
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
