"""Agent 1: Deck Intake.

Turns raw Bellforth pitch decks into structured marketing intelligence:
offerings, value props, positioning, messaging themes, tone, audience, and
visual style notes. The LLM is instructed to act as a brand/marketing
analyst extracting reusable messaging assets -- not to narratively
summarize the deck.

Two input modes:

- **.pptx / .pdf** -- text is extracted locally (python-pptx / pdfplumber)
  at registration time, then sent to the LLM as a text-only prompt during
  processing.
- **.png / .jpg / .jpeg** -- a photo or screenshot of a slide with no text
  layer. There's nothing to extract locally, so registration just records
  the file; processing sends the image directly to the LLM's vision
  capability in a single call. No OCR library is involved.

Either way, the LLM is only ever called during *processing*
(``_process_deck``), never during *registration* -- so pointing the agent
at a directory never spends anything on its own; only running the pending
decks through does.
"""

from __future__ import annotations

from pathlib import Path
from typing import Iterable

import structlog
from pydantic import BaseModel, Field

from pipeline.agents.base import Agent, AgentResult
from pipeline.db.models import Deck, DeckFileType, DeckInsight
from pipeline.llm.client import ImageInput, LLMError

logger = structlog.get_logger(__name__)

SUPPORTED_SUFFIXES = {
    ".pptx": DeckFileType.PPTX,
    ".pdf": DeckFileType.PDF,
    ".png": DeckFileType.PNG,
    ".jpg": DeckFileType.JPG,
    ".jpeg": DeckFileType.JPEG,
}

IMAGE_FILE_TYPES = {DeckFileType.PNG, DeckFileType.JPG, DeckFileType.JPEG}
IMAGE_MEDIA_TYPES = {
    DeckFileType.PNG: "image/png",
    DeckFileType.JPG: "image/jpeg",
    DeckFileType.JPEG: "image/jpeg",
}

_SYSTEM_PROMPT = """\
You are a brand and marketing analyst at a commercial real estate (CRE) and \
workplace-solutions firm. You are given content from one of the firm's own \
sales pitch decks -- either the full extracted text (slide content, \
speaker notes, and visual cues), or a direct photo/screenshot of a single \
slide.

Your job is NOT to summarize the deck narratively. Your job is to extract \
reusable marketing assets from it: how the company positions itself, what \
it actually offers, the value propositions it leads with, the recurring \
messaging themes, its tone of voice, its target audience, and what its \
visual identity conveys (colors, layout style, imagery cues -- if mentioned \
or implied in the extracted content).

Return strict JSON with exactly these fields:
- title: string, a short label for this deck's core pitch
- core_offerings: array of strings, concrete services/products offered
- value_propositions: array of strings, the "why us" claims made
- positioning_statements: array of strings, how the company differentiates itself
- messaging_themes: array of strings, recurring topics/angles
- tone_descriptors: array of strings, e.g. "confident", "data-driven", "consultative"
- target_audience: string, who this deck is written for
- visual_style_notes: string, colors/layout/imagery cues extracted from the slides
"""


class DeckInsightSchema(BaseModel):
    """Strict JSON schema the LLM must return for a single deck."""

    title: str = Field(default="")
    core_offerings: list[str] = Field(default_factory=list)
    value_propositions: list[str] = Field(default_factory=list)
    positioning_statements: list[str] = Field(default_factory=list)
    messaging_themes: list[str] = Field(default_factory=list)
    tone_descriptors: list[str] = Field(default_factory=list)
    target_audience: str = Field(default="")
    visual_style_notes: str = Field(default="")


def extract_pptx_text(path: Path) -> str:
    """Extract slide text, speaker notes, and image presence notes from a .pptx.

    OCR is out of scope. For each embedded picture we only record that a
    visual exists, its approximate position, and any alt text / name
    metadata python-pptx exposes -- enough for the LLM to factor visual
    identity into ``visual_style_notes`` without reading pixels.
    """
    from pptx import Presentation
    from pptx.enum.shapes import MSO_SHAPE_TYPE

    prs = Presentation(str(path))
    chunks: list[str] = []

    for slide_idx, slide in enumerate(prs.slides, start=1):
        slide_lines: list[str] = [f"--- Slide {slide_idx} ---"]

        for shape in slide.shapes:
            if shape.has_text_frame and shape.text_frame.text.strip():
                slide_lines.append(shape.text_frame.text.strip())
            if shape.shape_type == MSO_SHAPE_TYPE.PICTURE:
                alt_text = getattr(shape, "name", "image")
                slide_lines.append(
                    f"[Image present: name='{alt_text}', "
                    f"position=(left={shape.left}, top={shape.top}), "
                    f"size=(w={shape.width}, h={shape.height})]"
                )
            if shape.has_table:
                for row in shape.table.rows:
                    row_text = " | ".join(cell.text.strip() for cell in row.cells)
                    if row_text.strip(" |"):
                        slide_lines.append(row_text)

        notes_slide = slide.notes_slide if slide.has_notes_slide else None
        if notes_slide and notes_slide.notes_text_frame.text.strip():
            slide_lines.append(f"[Speaker notes: {notes_slide.notes_text_frame.text.strip()}]")

        chunks.append("\n".join(slide_lines))

    return "\n\n".join(chunks)


def extract_pdf_text(path: Path) -> str:
    """Extract page text and image presence notes from a .pdf via pdfplumber."""
    import pdfplumber

    chunks: list[str] = []
    with pdfplumber.open(str(path)) as pdf:
        for page_idx, page in enumerate(pdf.pages, start=1):
            page_lines: list[str] = [f"--- Page {page_idx} ---"]
            text = page.extract_text() or ""
            if text.strip():
                page_lines.append(text.strip())
            for img in page.images:
                page_lines.append(
                    f"[Image present: position=(x0={img.get('x0')}, top={img.get('top')}), "
                    f"size=(w={img.get('width')}, h={img.get('height')})]"
                )
            chunks.append("\n".join(page_lines))

    return "\n\n".join(chunks)


def extract_deck_text(path: Path) -> str:
    """Dispatch to the right extractor based on file suffix."""
    suffix = path.suffix.lower()
    if suffix == ".pptx":
        return extract_pptx_text(path)
    if suffix == ".pdf":
        return extract_pdf_text(path)
    raise ValueError(f"Unsupported deck file type: {suffix}")


def discover_deck_files(directory: Path) -> Iterable[Path]:
    """Yield all supported deck files under a directory (non-recursive-safe)."""
    for suffix in SUPPORTED_SUFFIXES:
        yield from sorted(directory.glob(f"*{suffix}"))


class DeckIntakeAgent(Agent):
    """Agent 1: extracts structured marketing intelligence from pitch decks.

    Two ways to feed it work:

    1. Point it at a directory/file path (``run(path=...)``) -- new decks
       found there are registered in the ``decks`` table (text extracted,
       ``processed=False``) and then processed.
    2. Call ``run()`` with no path -- it just processes any existing
       ``decks`` rows where ``processed=False`` (e.g. uploaded via another
       channel).

    Each deck is processed independently and idempotently: a deck already
    marked ``processed=True`` is never re-processed by a normal run.
    """

    name = "deck_intake"

    def run(self, path: str | Path | None = None) -> AgentResult:
        result = AgentResult(agent_name=self.name)
        self.logger.info("deck_intake_start", path=str(path) if path else None)

        with self.session_factory() as session:
            if path is not None:
                self._register_new_decks(session, Path(path))

            pending = session.query(Deck).filter(Deck.processed.is_(False)).all()
            self.logger.info("deck_intake_pending", count=len(pending))

            for deck in pending:
                try:
                    self._process_deck(session, deck)
                    result.processed_count += 1
                except Exception as exc:  # noqa: BLE001
                    self.logger.error("deck_intake_deck_failed", deck_id=str(deck.id), error=str(exc))
                    result.errors.append(f"{deck.filename}: {exc}")
                    result.skipped_count += 1

        self.logger.info(
            "deck_intake_finish",
            processed=result.processed_count,
            skipped=result.skipped_count,
            errors=len(result.errors),
        )
        return result

    def _register_new_decks(self, session, path: Path) -> None:
        """Add any not-yet-known deck files at ``path`` to the ``decks`` table.

        Purely local: text-based decks get their text extracted now (no LLM
        call); image decks are just recorded with ``raw_text=None`` since
        there's nothing to extract without a vision call, which is deferred
        to ``_process_deck``. Either way, registering decks never calls the
        LLM and never costs anything.
        """
        files = discover_deck_files(path) if path.is_dir() else [path]
        for file_path in files:
            suffix = file_path.suffix.lower()
            if suffix not in SUPPORTED_SUFFIXES:
                self.logger.warning("deck_intake_unsupported_file", file=str(file_path))
                continue

            exists = (
                session.query(Deck).filter(Deck.file_path == str(file_path)).first()
            )
            if exists:
                continue

            file_type = SUPPORTED_SUFFIXES[suffix]
            raw_text: str | None = None
            if file_type not in IMAGE_FILE_TYPES:
                try:
                    raw_text = extract_deck_text(file_path)
                except Exception as exc:  # noqa: BLE001
                    self.logger.error(
                        "deck_intake_extract_failed", file=str(file_path), error=str(exc)
                    )
                    continue

            deck = Deck(
                filename=file_path.name,
                file_path=str(file_path),
                file_type=file_type,
                raw_text=raw_text,
                processed=False,
            )
            session.add(deck)
            session.flush()
            self.logger.info("deck_intake_registered", deck_id=str(deck.id), filename=deck.filename)

    def _process_deck(self, session, deck: Deck) -> None:
        if deck.file_type in IMAGE_FILE_TYPES:
            parsed = self._extract_insights_from_image(deck)
        else:
            if not deck.raw_text or not deck.raw_text.strip():
                raise ValueError("deck has no extracted text to analyze")

            user_prompt = (
                f"Deck filename: {deck.filename}\n"
                f"Target company (if known): {deck.target_company or 'Bellforth'}\n"
                f"Target industry (if known): {deck.target_industry or 'unspecified'}\n\n"
                f"Extracted deck content:\n{deck.raw_text}"
            )
            try:
                parsed = self.llm_client.complete_json(
                    system=_SYSTEM_PROMPT, user=user_prompt, schema=DeckInsightSchema
                )
            except LLMError as exc:
                raise ValueError(f"LLM extraction failed: {exc}") from exc

        insight = DeckInsight(
            deck_id=deck.id,
            title=parsed.title,
            core_offerings=parsed.core_offerings,
            value_propositions=parsed.value_propositions,
            positioning_statements=parsed.positioning_statements,
            messaging_themes=parsed.messaging_themes,
            tone_descriptors=parsed.tone_descriptors,
            target_audience=parsed.target_audience,
            visual_style_notes=parsed.visual_style_notes,
        )
        session.add(insight)
        deck.processed = True
        session.flush()

    def _extract_insights_from_image(self, deck: Deck) -> DeckInsightSchema:
        """Single vision call: send the slide photo directly to the LLM.

        No separate text-extraction step exists for images (there's no text
        layer to pull from a photo), so this does registration + analysis
        in one shot rather than the two-phase flow text-based decks use.
        """
        image_path = Path(deck.file_path)
        if not image_path.exists():
            raise ValueError(f"image file not found on disk: {image_path}")

        media_type = IMAGE_MEDIA_TYPES[deck.file_type]
        user_prompt = (
            f"Deck filename: {deck.filename}\n"
            f"Target company (if known): {deck.target_company or 'Bellforth'}\n"
            f"Target industry (if known): {deck.target_industry or 'unspecified'}\n\n"
            "The attached image is a photo or screenshot of a single slide. Read its "
            "text and visual content directly and extract marketing intelligence from it."
        )
        try:
            return self.llm_client.complete_json_with_images(
                system=_SYSTEM_PROMPT,
                user=user_prompt,
                images=[ImageInput.from_file(image_path, media_type=media_type)],
                schema=DeckInsightSchema,
            )
        except LLMError as exc:
            raise ValueError(f"LLM vision extraction failed: {exc}") from exc
