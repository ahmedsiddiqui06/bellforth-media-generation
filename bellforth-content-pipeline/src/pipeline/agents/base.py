"""Shared agent interface.

Every agent in the pipeline (deck intake, competitor scan, content
generation) implements the same shape: it's constructed with a DB session
factory and an :class:`~pipeline.llm.client.LLMClient`, and exposes a
``run()`` method that returns an :class:`AgentResult` describing what it
did. This keeps the orchestrator's stage-running logic uniform.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Callable

import structlog
from sqlalchemy.orm import Session

from pipeline.llm.client import LLMClient


@dataclass
class AgentResult:
    """Outcome of a single agent run, for logging and orchestrator reporting."""

    agent_name: str
    processed_count: int = 0
    skipped_count: int = 0
    errors: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        """True if the run completed without errors (individual skips are fine)."""
        return not self.errors


class Agent(ABC):
    """Base class for all pipeline agents.

    Parameters
    ----------
    session_factory:
        A zero-arg callable returning a context-managed
        :class:`~sqlalchemy.orm.Session` (typically
        :func:`pipeline.db.session.get_session`). Injected rather than
        imported directly so tests can point agents at a temp SQLite DB.
    llm_client:
        The shared :class:`~pipeline.llm.client.LLMClient`. Pass one built
        with ``mock=True`` in tests.
    """

    name: str = "agent"

    def __init__(self, session_factory: Callable[[], Session], llm_client: LLMClient) -> None:
        self.session_factory = session_factory
        self.llm_client = llm_client
        self.logger = structlog.get_logger(self.__class__.__name__)

    @abstractmethod
    def run(self, **kwargs) -> AgentResult:
        """Execute the agent's work and return a summary result."""
        raise NotImplementedError
