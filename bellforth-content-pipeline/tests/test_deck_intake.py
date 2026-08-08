"""Tests for Agent 1 (deck intake)."""

from __future__ import annotations

import json

import pytest

from pipeline.agents.deck_intake import (
    DeckIntakeAgent,
    DeckInsightSchema,
    discover_deck_files,
    extract_deck_text,
)
from pipeline.db.models import Deck, DeckFileType, DeckInsight

# Minimal valid 1x1 PNG, reused across image-ingestion tests.
_MINIMAL_PNG_BYTES = bytes.fromhex(
    "89504e470d0a1a0a0000000d494844520000000100000001080600000"
    "01f15c4890000000a49444154789c6360000002000155670a2a00000000"
    "49454e44ae426082"
)

VALID_INSIGHT_JSON = json.dumps(
    {
        "title": "Smarter Workplace Solutions",
        "core_offerings": ["Asset management", "Technology enablement", "CRE consulting"],
        "value_propositions": ["Single partner for portfolio + tech", "Data-driven decisions"],
        "positioning_statements": ["The modern alternative to legacy CRE advisors"],
        "messaging_themes": ["efficiency", "transparency", "technology-forward"],
        "tone_descriptors": ["confident", "consultative", "modern"],
        "target_audience": "CFOs and heads of real estate at mid-to-large enterprises",
        "visual_style_notes": "Deep navy and purple palette, bold sans-serif headlines, generous whitespace",
    }
)


def _make_unprocessed_deck(session, raw_text: str = "Slide 1: We help you find smarter CRE.") -> Deck:
    deck = Deck(
        filename="pitch.pptx",
        file_path="/tmp/pitch.pptx",
        file_type=DeckFileType.PPTX,
        raw_text=raw_text,
        processed=False,
    )
    session.add(deck)
    session.flush()
    session.refresh(deck)
    return deck


def test_processes_existing_unprocessed_deck(session_factory, mock_llm):
    with session_factory() as session:
        deck = _make_unprocessed_deck(session)
        deck_id = deck.id

    mock_llm.queue_mock_response(VALID_INSIGHT_JSON)

    agent = DeckIntakeAgent(session_factory=session_factory, llm_client=mock_llm)
    result = agent.run()

    assert result.processed_count == 1
    assert result.errors == []

    with session_factory() as session:
        deck = session.get(Deck, deck_id)
        assert deck.processed is True

        insight = session.query(DeckInsight).filter(DeckInsight.deck_id == deck_id).one()
        assert insight.title == "Smarter Workplace Solutions"
        assert "Asset management" in insight.core_offerings
        assert insight.tone_descriptors == ["confident", "consultative", "modern"]


def test_skips_deck_with_no_text_and_records_error(session_factory, mock_llm):
    with session_factory() as session:
        _make_unprocessed_deck(session, raw_text="   ")

    agent = DeckIntakeAgent(session_factory=session_factory, llm_client=mock_llm)
    result = agent.run()

    assert result.processed_count == 0
    assert result.skipped_count == 1
    assert len(result.errors) == 1

    with session_factory() as session:
        deck = session.query(Deck).one()
        assert deck.processed is False


def test_already_processed_decks_are_not_reprocessed(session_factory, mock_llm):
    with session_factory() as session:
        deck = _make_unprocessed_deck(session)
        deck.processed = True
        session.flush()

    agent = DeckIntakeAgent(session_factory=session_factory, llm_client=mock_llm)
    result = agent.run()

    assert result.processed_count == 0
    assert result.skipped_count == 0


def test_invalid_json_then_valid_json_on_retry_succeeds(session_factory, mock_llm):
    with session_factory() as session:
        _make_unprocessed_deck(session)

    mock_llm.queue_mock_response("not valid json at all")
    mock_llm.queue_mock_response(VALID_INSIGHT_JSON)

    agent = DeckIntakeAgent(session_factory=session_factory, llm_client=mock_llm)
    result = agent.run()

    assert result.processed_count == 1
    assert result.errors == []


def test_insight_schema_defaults_are_safe():
    insight = DeckInsightSchema()
    assert insight.core_offerings == []
    assert insight.title == ""


def test_extract_pptx_text_reads_slide_and_notes(tmp_path):
    pptx = pytest.importorskip("pptx")
    from pptx.util import Inches

    prs = pptx.Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[1])
    slide.shapes.title.text = "Experience Smarter Real Estate"
    body = slide.placeholders[1]
    body.text_frame.text = "We combine asset management and technology enablement."
    slide.notes_slide.notes_text_frame.text = "Emphasize the tech-enabled differentiation."

    pic_path = tmp_path / "logo.png"
    # Minimal 1x1 PNG
    pic_path.write_bytes(
        bytes.fromhex(
            "89504e470d0a1a0a0000000d494844520000000100000001080600000"
            "01f15c4890000000a49444154789c6360000002000155670a2a00000000"
            "49454e44ae426082"
        )
    )
    slide.shapes.add_picture(str(pic_path), Inches(1), Inches(1))

    deck_path = tmp_path / "deck.pptx"
    prs.save(str(deck_path))

    text = extract_deck_text(deck_path)

    assert "Experience Smarter Real Estate" in text
    assert "technology enablement" in text
    assert "Speaker notes" in text
    assert "Image present" in text


# --- Image deck ingestion (vision path) -----------------------------------------


def test_discover_deck_files_finds_images_alongside_pptx_pdf(tmp_path):
    (tmp_path / "deck.pptx").write_bytes(b"x")
    (tmp_path / "deck.pdf").write_bytes(b"x")
    (tmp_path / "slide.png").write_bytes(_MINIMAL_PNG_BYTES)
    (tmp_path / "slide.jpg").write_bytes(b"x")
    (tmp_path / "notes.txt").write_bytes(b"x")  # unsupported, should be ignored

    found = {p.name for p in discover_deck_files(tmp_path)}
    assert found == {"deck.pptx", "deck.pdf", "slide.png", "slide.jpg"}


def test_registering_image_deck_does_not_call_llm(tmp_path, session_factory, mock_llm):
    image_path = tmp_path / "slide.png"
    image_path.write_bytes(_MINIMAL_PNG_BYTES)

    # Queue exactly one response -- only the *processing* vision call should
    # consume it. If registration also called the LLM, this response would
    # be consumed too early and the real processing call would fall back to
    # the "{}" default, which would still pass loosely-typed assertions but
    # fail the stricter title check below.
    mock_llm.queue_mock_response(VALID_INSIGHT_JSON)

    agent = DeckIntakeAgent(session_factory=session_factory, llm_client=mock_llm)
    result = agent.run(path=str(image_path))

    assert result.processed_count == 1
    assert result.errors == []

    with session_factory() as session:
        deck = session.query(Deck).one()
        assert deck.file_type == DeckFileType.PNG
        assert deck.processed is True
        insight = session.query(DeckInsight).filter(DeckInsight.deck_id == deck.id).one()
        assert insight.title == "Smarter Workplace Solutions"


def test_image_deck_processing_uses_vision_call(tmp_path, session_factory, mock_llm):
    image_path = tmp_path / "slide.jpg"
    image_path.write_bytes(_MINIMAL_PNG_BYTES)

    calls = {"json": 0, "json_with_images": 0}
    orig_json = mock_llm.complete_json
    orig_json_images = mock_llm.complete_json_with_images

    def _tracked_json(*args, **kwargs):
        calls["json"] += 1
        return orig_json(*args, **kwargs)

    def _tracked_json_images(*args, **kwargs):
        calls["json_with_images"] += 1
        return orig_json_images(*args, **kwargs)

    mock_llm.complete_json = _tracked_json  # type: ignore[assignment]
    mock_llm.complete_json_with_images = _tracked_json_images  # type: ignore[assignment]
    mock_llm.queue_mock_response(VALID_INSIGHT_JSON)

    agent = DeckIntakeAgent(session_factory=session_factory, llm_client=mock_llm)
    result = agent.run(path=str(image_path))

    assert result.processed_count == 1
    assert calls["json_with_images"] == 1
    assert calls["json"] == 0


def test_image_deck_missing_file_at_processing_time(tmp_path, session_factory, mock_llm):
    image_path = tmp_path / "slide.png"
    image_path.write_bytes(_MINIMAL_PNG_BYTES)

    agent = DeckIntakeAgent(session_factory=session_factory, llm_client=mock_llm)
    agent.run(path=str(image_path))  # registers + processes successfully first

    # Now register a second, never-processed image deck whose file disappears
    # before processing runs.
    with session_factory() as session:
        deck = Deck(
            filename="ghost.png",
            file_path=str(tmp_path / "ghost.png"),
            file_type=DeckFileType.PNG,
            raw_text=None,
            processed=False,
        )
        session.add(deck)

    result = agent.run()

    assert result.processed_count == 0
    assert result.skipped_count == 1
    assert any("not found on disk" in err for err in result.errors)
