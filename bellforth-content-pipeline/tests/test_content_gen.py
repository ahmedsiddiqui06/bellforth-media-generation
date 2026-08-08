"""Tests for Agent 3 (content generation)."""

from __future__ import annotations

import json

from pipeline.agents.content_gen import (
    BRAND_ACCENT_PURPLE,
    BRAND_BACKGROUND_LAVENDER,
    BRAND_PRIMARY_NAVY,
    ContentGenerationAgent,
    ensure_brand_system_in_brief,
    render_sample_mockup_svg,
)
from pipeline.db.models import DeckInsight, Deck, DeckFileType, GeneratedPost, Platform, PostStatus


def _batch_json(n: int = 2, image_brief: str | None = None) -> str:
    brief = image_brief or (
        f"On-brand hero image using {BRAND_PRIMARY_NAVY} and {BRAND_ACCENT_PURPLE} "
        f"with {BRAND_BACKGROUND_LAVENDER} background and topographic contour texture."
    )
    return json.dumps(
        {
            "posts": [
                {
                    "post_copy": f"Post number {i+1}: smarter CRE decisions start here.",
                    "hashtags": ["#CRE", "#PropTech"],
                    "image_brief": brief,
                    "responding_to_theme": "competitor generic AI hype" if i == 0 else "",
                }
                for i in range(n)
            ]
        }
    )


def _seed_deck_insight(session) -> DeckInsight:
    deck = Deck(
        filename="pitch.pptx",
        file_path="/tmp/pitch.pptx",
        file_type=DeckFileType.PPTX,
        raw_text="text",
        processed=True,
    )
    session.add(deck)
    session.flush()
    insight = DeckInsight(
        deck_id=deck.id,
        title="Smarter CRE",
        core_offerings=["Asset management", "Technology enablement"],
        value_propositions=["Single partner for portfolio + tech"],
        positioning_statements=["The modern alternative"],
        messaging_themes=["efficiency"],
        tone_descriptors=["confident"],
        target_audience="CFOs",
        visual_style_notes="Navy and purple, bold sans-serif",
    )
    session.add(insight)
    session.flush()
    return insight


# --- ensure_brand_system_in_brief --------------------------------------------


def test_ensure_brand_system_noop_when_colors_present():
    brief = f"Hero shot using {BRAND_PRIMARY_NAVY}, {BRAND_ACCENT_PURPLE}, {BRAND_BACKGROUND_LAVENDER}."
    assert ensure_brand_system_in_brief(brief) == brief


def test_ensure_brand_system_appends_when_missing():
    brief = "A generic photo of a skyscraper."
    result = ensure_brand_system_in_brief(brief)
    assert BRAND_PRIMARY_NAVY in result
    assert BRAND_ACCENT_PURPLE in result
    assert BRAND_BACKGROUND_LAVENDER in result
    assert "generic photo of a skyscraper" in result


def test_ensure_brand_system_handles_empty_brief():
    result = ensure_brand_system_in_brief("")
    assert BRAND_PRIMARY_NAVY in result


# --- render_sample_mockup_svg -------------------------------------------------


def test_sample_mockup_is_self_contained_svg_with_brand_colors():
    svg = render_sample_mockup_svg(headline="Experience Smarter Real Estate")
    assert svg.strip().startswith("<svg")
    assert BRAND_PRIMARY_NAVY in svg
    assert BRAND_ACCENT_PURPLE in svg
    assert BRAND_BACKGROUND_LAVENDER in svg
    assert "Experience Smarter Real Estate" in svg


def test_sample_mockup_escapes_xml_special_chars():
    svg = render_sample_mockup_svg(headline="Smarter CRE & <Tech>")
    assert "&amp;" in svg
    assert "&lt;Tech&gt;" in svg
    assert "<Tech>" not in svg


# --- ContentGenerationAgent ---------------------------------------------------


def test_agent_generates_posts_for_all_platforms(session_factory, mock_llm, tmp_path):
    with session_factory() as session:
        _seed_deck_insight(session)

    for _ in Platform:
        mock_llm.queue_mock_response(_batch_json(n=2))

    agent = ContentGenerationAgent(
        session_factory=session_factory, llm_client=mock_llm, output_dir=tmp_path / "output"
    )
    result = agent.run(platform="all", count=2)

    assert result.errors == []
    assert result.processed_count == 2 * len(list(Platform))

    with session_factory() as session:
        posts = session.query(GeneratedPost).all()
        platforms_seen = {p.platform for p in posts}
        assert platforms_seen == set(Platform)
        assert all(p.status == PostStatus.DRAFT for p in posts)
        assert all(BRAND_PRIMARY_NAVY in p.image_brief for p in posts)


def test_agent_generates_for_single_platform(session_factory, mock_llm, tmp_path):
    with session_factory() as session:
        _seed_deck_insight(session)

    mock_llm.queue_mock_response(_batch_json(n=3))

    agent = ContentGenerationAgent(
        session_factory=session_factory, llm_client=mock_llm, output_dir=tmp_path / "output"
    )
    result = agent.run(platform="linkedin", count=3)

    assert result.processed_count == 3
    with session_factory() as session:
        posts = session.query(GeneratedPost).all()
        assert all(p.platform == Platform.LINKEDIN for p in posts)


def test_agent_writes_sample_mockup_file(session_factory, mock_llm, tmp_path):
    with session_factory() as session:
        _seed_deck_insight(session)

    mock_llm.queue_mock_response(_batch_json(n=1))
    output_dir = tmp_path / "output"

    agent = ContentGenerationAgent(
        session_factory=session_factory, llm_client=mock_llm, output_dir=output_dir
    )
    agent.run(platform="linkedin", count=1)

    mockup_file = output_dir / "sample_mockup.svg"
    assert mockup_file.exists()
    content = mockup_file.read_text()
    assert "<svg" in content
    assert BRAND_ACCENT_PURPLE in content


def test_agent_respects_count_even_if_llm_overproduces(session_factory, mock_llm, tmp_path):
    with session_factory() as session:
        _seed_deck_insight(session)

    mock_llm.queue_mock_response(_batch_json(n=5))

    agent = ContentGenerationAgent(
        session_factory=session_factory, llm_client=mock_llm, output_dir=tmp_path / "output"
    )
    result = agent.run(platform="twitter", count=3)

    assert result.processed_count == 3


def test_agent_records_error_when_llm_fails_for_a_platform(session_factory, mock_llm, tmp_path):
    with session_factory() as session:
        _seed_deck_insight(session)

    # No mock response queued -> LLMClient returns "{}" -> valid empty batch,
    # not a failure. Force a genuine failure by monkeypatching complete_json.
    def _boom(*args, **kwargs):
        raise Exception("LLM unreachable")

    mock_llm.complete_json = _boom  # type: ignore[assignment]

    agent = ContentGenerationAgent(
        session_factory=session_factory, llm_client=mock_llm, output_dir=tmp_path / "output"
    )
    result = agent.run(platform="linkedin", count=2)

    assert result.processed_count == 0
    assert len(result.errors) == 1
    assert "linkedin" in result.errors[0]
