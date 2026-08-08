"""Triggers a full pipeline run (Intake -> Scan -> Generate) from the dashboard."""

from __future__ import annotations

import structlog
from fastapi import APIRouter

from pipeline.api.schemas import PipelineRunOut, StageResultOut
from pipeline.db.session import get_session
from pipeline.llm.client import LLMClient
from pipeline.orchestrator import Pipeline

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/api/pipeline", tags=["pipeline"])


@router.post("/run", response_model=PipelineRunOut)
def run_pipeline() -> PipelineRunOut:
    """Run Intake -> Scan -> Generate synchronously and return a summary.

    Uses :func:`pipeline.db.session.get_session` directly (one transaction
    per stage, per the orchestrator's contract) rather than the per-request
    ``get_db`` dependency used elsewhere -- a pipeline run needs three
    separate commits, not one commit tied to the HTTP request lifecycle.

    This runs synchronously and can take a while for real (non-mock) LLM
    calls; the frontend is expected to show a loading state while it waits.
    """
    logger.info("api_pipeline_run_triggered")
    result = Pipeline(session_factory=get_session, llm_client=LLMClient()).run_all()
    return PipelineRunOut(
        ok=result.ok,
        stage_results=[
            StageResultOut(
                agent_name=r.agent_name,
                processed_count=r.processed_count,
                skipped_count=r.skipped_count,
                errors=r.errors,
            )
            for r in result.stage_results
        ],
    )
