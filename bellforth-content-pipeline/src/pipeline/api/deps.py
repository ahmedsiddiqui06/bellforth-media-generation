"""FastAPI dependencies."""

from __future__ import annotations

from typing import Iterator

from sqlalchemy.orm import Session

from pipeline.db.session import SessionLocal


def get_db() -> Iterator[Session]:
    """Yield a request-scoped SQLAlchemy session; commits on success.

    Mirrors the commit/rollback/close contract of
    :func:`pipeline.db.session.get_session`, adapted to FastAPI's
    generator-dependency pattern (yield once, cleanup after the response).
    """
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
