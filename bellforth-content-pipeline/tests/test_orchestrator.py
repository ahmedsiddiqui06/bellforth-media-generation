"""Integration test for the orchestrator: full run and single-stage runs,
all with a mocked LLM end-to-end (no network calls)."""

from __future__ import annotations

import json

from pipeline.agents.base import AgentResult
from pipeline.db.models import Deck, DeckFileType, DeckInsight, GeneratedPost, Platform, PostStatus
from pipeline.orchestrator import Pipeline, PipelineRunResult

DECK_INSIGHT_JSON = json.dumps(
    {
        "title": "Smarter CRE",
        "core_offerings": ["Asset management", "Technology enablement"],
        "value_propositions": ["Single partner for portfolio + tech"],
        "positioning_statements": ["The modern alternative to legacy CRE advisors"],
        "messaging_themes": ["efficiency", "transparency"],
        "tone_descriptors": ["confident", "consultative"],
        "target_audience": "CFOs and heads of real estate",
        "visual_style_notes": "Navy and purple, bold sans-serif, generous whitespace",
    }
)

GEN_BATCH_JSON = json.dumps(
    {
        "posts": [
            {
                "post_copy": "Smarter CRE decisions start with the right partner.",
                "hashtags": ["#CRE"],
                "image_brief": "Navy #1C1C4E and purple #3B1E6D hero with #F4F3F7 background and topographic texture.",
                "responding_to_theme": "",
            }
        ]
    }
)


def _seed_unprocessed_deck(session) -> None:
    deck = Deck(
        filename="pitch.pptx",
        file_path="/tmp/pitch.pptx",
        file_type=DeckFileType.PPTX,
        raw_text="Slide 1: We help you find smarter CRE and workplace solutions.",
        processed=False,
    )
    session.add(deck)


def test_run_all_executes_stages_in_order_and_persists_results(session_factory, mock_llm):
    with session_factory() as session:
        _seed_unprocessed_deck(session)

    mock_llm.queue_mock_response(DECK_INSIGHT_JSON)  # deck intake
    for _ in Platform:  # one generation batch per platform
        mock_llm.queue_mock_response(GEN_BATCH_JSON)

    pipeline = Pipeline(session_factory=session_factory, llm_client=mock_llm)
    result = pipeline.run_all(count=1)

    assert isinstance(result, PipelineRunResult)
    assert [r.agent_name for r in result.stage_results] == [
        "deck_intake",
        "competitor_scan",
        "content_gen",
    ]

    deck_intake_result, competitor_scan_result, content_gen_result = result.stage_results
    assert deck_intake_result.processed_count == 1
    assert competitor_scan_result.processed_count == 0  # no sources configured in test env
    assert content_gen_result.processed_count == len(list(Platform))
    assert result.ok is True

    with session_factory() as session:
        assert session.query(DeckInsight).count() == 1
        assert session.query(GeneratedPost).count() == len(list(Platform))
        assert all(p.status == PostStatus.DRAFT for p in session.query(GeneratedPost).all())


def test_stages_can_be_run_independently(session_factory, mock_llm):
    pipeline = Pipeline(session_factory=session_factory, llm_client=mock_llm)

    scan_result = pipeline.scan_competitors()
    assert scan_result.agent_name == "competitor_scan"

    mock_llm.queue_mock_response(GEN_BATCH_JSON)
    gen_result = pipeline.generate_content(platform="linkedin", count=1)
    assert gen_result.agent_name == "content_gen"
    assert gen_result.processed_count == 1


def test_run_all_is_idempotent_on_rerun(session_factory, mock_llm):
    """A second run_all shouldn't reprocess the already-ingested deck."""
    with session_factory() as session:
        _seed_unprocessed_deck(session)

    mock_llm.queue_mock_response(DECK_INSIGHT_JSON)
    for _ in Platform:
        mock_llm.queue_mock_response(GEN_BATCH_JSON)

    pipeline = Pipeline(session_factory=session_factory, llm_client=mock_llm)
    pipeline.run_all(count=1)

    # Second run: no new mock deck-insight response queued for deck intake
    # (would raise/consume "{}" if it tried) -- if the deck were reprocessed
    # this would still "succeed" but create a duplicate DeckInsight, which
    # we assert against below.
    for _ in Platform:
        mock_llm.queue_mock_response(GEN_BATCH_JSON)
    second = pipeline.run_all(count=1)

    assert second.stage_results[0].processed_count == 0  # deck already processed

    with session_factory() as session:
        assert session.query(DeckInsight).count() == 1


def test_pipeline_run_result_ok_reflects_stage_errors():
    result = PipelineRunResult(
        stage_results=[
            AgentResult(agent_name="a", processed_count=1),
            AgentResult(agent_name="b", errors=["boom"]),
        ]
    )
    assert result.ok is False
