"""Pipeline orchestrator.

Runs the three agents in order -- Deck Intake -> Competitor Scan -> Content
Generation -- or runs any single stage independently.

Design note: this is a linear 3-stage sequential pipeline, which doesn't
need LangGraph's graph/state-machine machinery to express. A plain
orchestrator class with one method per stage is simpler to read, test, and
debug, so that's what's used here -- per the project brief's explicit
"fall back to a plain orchestrator class if LangGraph adds too much
complexity" guidance. ``langgraph`` remains a declared dependency so this
can be swapped for a real graph later without a dependency change.

Each stage's agent wraps its own work in one ``session_factory()`` context
manager (one commit at the end of a successful stage, rollback on an
unexpected exception) -- i.e. a transaction-per-stage pattern. A failure in
a later stage therefore never touches data already committed by an earlier
stage.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

import structlog
from sqlalchemy.orm import Session

from pipeline.agents.base import AgentResult
from pipeline.agents.competitor_scan import CompetitorScanAgent
from pipeline.agents.content_gen import ContentGenerationAgent
from pipeline.agents.deck_intake import DeckIntakeAgent
from pipeline.llm.client import LLMClient

logger = structlog.get_logger(__name__)


@dataclass
class PipelineRunResult:
    """Aggregate result of a full (or partial) pipeline run."""

    stage_results: list[AgentResult] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        """True only if every stage that ran completed without errors."""
        return all(r.ok for r in self.stage_results)

    def summary(self) -> str:
        return "\n".join(
            f"{r.agent_name}: processed={r.processed_count} skipped={r.skipped_count} "
            f"errors={len(r.errors)}"
            for r in self.stage_results
        )


class Pipeline:
    """Orchestrates Deck Intake -> Competitor Scan -> Content Generation.

    Each stage method (``ingest_decks``, ``scan_competitors``,
    ``generate_content``) can be called independently -- the CLI's
    single-stage commands map directly onto them. ``run_all`` chains all
    three, collecting each stage's :class:`~pipeline.agents.base.AgentResult`
    even if a later stage fails, so partial progress is always visible.
    """

    def __init__(
        self, session_factory: Callable[[], Session], llm_client: LLMClient | None = None
    ) -> None:
        self.session_factory = session_factory
        self.llm_client = llm_client or LLMClient()

    def ingest_decks(self, path: str | None = None) -> AgentResult:
        """Run Agent 1 (deck intake). ``path`` may be a file, directory, or None."""
        agent = DeckIntakeAgent(session_factory=self.session_factory, llm_client=self.llm_client)
        return agent.run(path=path)

    def scan_competitors(self) -> AgentResult:
        """Run Agent 2 (competitor scan) against configured sources."""
        agent = CompetitorScanAgent(session_factory=self.session_factory, llm_client=self.llm_client)
        return agent.run()

    def generate_content(self, platform: str = "all", count: int | None = None) -> AgentResult:
        """Run Agent 3 (content generation) for one platform or all of them."""
        agent = ContentGenerationAgent(session_factory=self.session_factory, llm_client=self.llm_client)
        return agent.run(platform=platform, count=count)

    def run_all(
        self,
        deck_path: str | None = None,
        platform: str = "all",
        count: int | None = None,
    ) -> PipelineRunResult:
        """Run Intake -> Scan -> Generate in sequence.

        Each stage is idempotent (safe to re-run: already-processed decks
        and already-seen competitor posts are skipped, not reprocessed).
        Per-item failures within a stage are caught by the agent itself and
        recorded in that stage's ``AgentResult.errors`` rather than halting
        the run; only a genuinely unexpected exception propagates out of
        this method, and even then every prior stage's results are already
        committed and safe.
        """
        logger.info("pipeline_run_all_start")
        result = PipelineRunResult()

        result.stage_results.append(self.ingest_decks(path=deck_path))
        result.stage_results.append(self.scan_competitors())
        result.stage_results.append(self.generate_content(platform=platform, count=count))

        logger.info("pipeline_run_all_finish", ok=result.ok, summary=result.summary())
        return result
