"""Shared pytest fixtures: a temp-SQLite session factory and a mock LLM client.

No network calls or API keys are needed to run the suite -- every agent
test uses ``mock_llm`` (an :class:`~pipeline.llm.client.LLMClient` with
``mock=True``) and ``session_factory`` (backed by a throwaway SQLite file
per test, via ``tmp_path``).
"""

from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
from typing import Callable, Iterator

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from pipeline.db.models import Base
from pipeline.llm.client import LLMClient


@pytest.fixture()
def db_engine(tmp_path: Path):
    """A fresh SQLite engine with all tables created, backed by a temp file."""
    db_path = tmp_path / "test.db"
    engine = create_engine(
        f"sqlite:///{db_path}", connect_args={"check_same_thread": False}, future=True
    )
    Base.metadata.create_all(bind=engine)
    yield engine
    engine.dispose()


@pytest.fixture()
def session_factory(db_engine) -> Callable[[], Iterator[Session]]:
    """A zero-arg context-manager factory matching ``pipeline.db.session.get_session``."""
    SessionLocal = sessionmaker(
        bind=db_engine, autoflush=False, expire_on_commit=False, future=True
    )

    @contextmanager
    def _get_session():
        session = SessionLocal()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    return _get_session


@pytest.fixture()
def mock_llm() -> LLMClient:
    """An :class:`LLMClient` in mock mode with an empty response queue.

    Tests populate it via ``mock_llm.queue_mock_response(json_string)``.
    """
    return LLMClient(model="test-model", mock=True)
