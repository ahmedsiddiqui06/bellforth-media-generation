"""Pydantic request/response schemas for the FastAPI layer.

These are pure serialization schemas -- the single source of truth for the
data model stays in :mod:`pipeline.db.models` (SQLAlchemy). Every ``*Out``
model here mirrors ORM columns via ``from_attributes``; nothing redefines
the schema independently.
"""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from pipeline.db.models import DeckFileType, Platform, PostStatus

# --- Decks -------------------------------------------------------------------


class DeckOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    filename: str
    file_path: str
    file_type: DeckFileType
    target_company: str | None
    target_industry: str | None
    processed: bool
    created_at: datetime
    updated_at: datetime


class DeckInsightOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    deck_id: UUID
    title: str | None
    core_offerings: list[str]
    value_propositions: list[str]
    positioning_statements: list[str]
    messaging_themes: list[str]
    tone_descriptors: list[str]
    target_audience: str | None
    visual_style_notes: str | None
    created_at: datetime


class DeckDetailOut(DeckOut):
    raw_text: str | None
    insights: list[DeckInsightOut] = Field(default_factory=list)


# --- Competitor posts ----------------------------------------------------------


class CompetitorPostOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    competitor_name: str
    platform: str
    source_url: str | None
    post_text: str
    published_date: datetime | None
    topic_themes: list[str]
    hooks: list[str]
    format_pattern: str | None
    created_at: datetime


# --- Generated posts -----------------------------------------------------------


class GeneratedPostOut(BaseModel):
    """Note: ``has_mockup`` is derived (``bool(mockup_svg_path)``) rather than
    exposing the server-side file path directly -- see
    ``GET /api/generated-posts/{id}/mockup`` for the actual SVG content."""

    id: UUID
    platform: Platform
    post_copy: str
    hashtags: list[str]
    image_brief: str | None
    responding_to_theme: str | None
    source_deck_insight_id: UUID | None
    source_competitor_post_id: UUID | None
    status: PostStatus
    review_notes: str | None
    has_mockup: bool = False
    created_at: datetime
    updated_at: datetime


class GeneratedPostUpdate(BaseModel):
    """PATCH body for editing a draft. Both fields optional; send only what changed."""

    post_copy: str | None = Field(default=None, min_length=1)
    hashtags: list[str] | None = None


class RejectRequest(BaseModel):
    review_notes: str = Field(..., min_length=1, description="Reason for rejecting this post.")


# --- Pipeline run --------------------------------------------------------------


class StageResultOut(BaseModel):
    agent_name: str
    processed_count: int
    skipped_count: int
    errors: list[str]


class PipelineRunOut(BaseModel):
    ok: bool
    stage_results: list[StageResultOut]


# --- Stats -----------------------------------------------------------------------


class StatsOut(BaseModel):
    total_decks: int
    total_competitor_posts: int
    drafts_awaiting_review: int
    approved_count: int
    rejected_count: int
    published_count: int
