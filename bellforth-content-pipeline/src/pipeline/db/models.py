"""SQLAlchemy 2.0 ORM models for the content pipeline.

Every table uses a UUID primary key and ``created_at`` / ``updated_at``
timestamps via :class:`TimestampMixin`. JSON-typed columns (arrays of
strings, metadata blobs) use the generic :class:`~sqlalchemy.JSON` type so
the same models work against both PostgreSQL and the SQLite local fallback.
"""

from __future__ import annotations

import enum
import uuid
from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy.types import JSON, TypeDecorator, CHAR


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class GUID(TypeDecorator):
    """Platform-independent UUID column.

    Stores as PostgreSQL's native UUID type when available, otherwise as a
    32-character hex string (SQLite / other backends).
    """

    impl = CHAR
    cache_ok = True

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql":
            from sqlalchemy.dialects.postgresql import UUID as PG_UUID

            return dialect.type_descriptor(PG_UUID(as_uuid=True))
        return dialect.type_descriptor(CHAR(32))

    def process_bind_param(self, value, dialect):
        if value is None:
            return value
        if dialect.name == "postgresql":
            return str(value)
        if not isinstance(value, uuid.UUID):
            value = uuid.UUID(value)
        return value.hex

    def process_result_value(self, value, dialect):
        if value is None:
            return value
        if isinstance(value, uuid.UUID):
            return value
        return uuid.UUID(value)


class Base(DeclarativeBase):
    """Declarative base for all pipeline models."""


class TimestampMixin:
    """Adds ``created_at`` / ``updated_at`` columns to a model."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )


class UUIDPKMixin:
    """Adds a UUID primary key column named ``id``."""

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)


class PostStatus(str, enum.Enum):
    """Lifecycle status of a generated post. Nothing auto-publishes."""

    DRAFT = "draft"
    APPROVED = "approved"
    REJECTED = "rejected"
    PUBLISHED = "published"


class Platform(str, enum.Enum):
    """Supported target social platforms."""

    LINKEDIN = "linkedin"
    TWITTER = "twitter"
    FACEBOOK = "facebook"


class DeckFileType(str, enum.Enum):
    """Supported source deck file formats.

    PPTX/PDF go through text extraction (python-pptx / pdfplumber). PNG/JPG/
    JPEG are photos or screenshots of a slide with no text layer -- Agent 1
    routes those through a vision LLM call instead (see
    ``pipeline.agents.deck_intake``).
    """

    PPTX = "pptx"
    PDF = "pdf"
    PNG = "png"
    JPG = "jpg"
    JPEG = "jpeg"


class Deck(UUIDPKMixin, TimestampMixin, Base):
    """A raw pitch deck uploaded for intake by Agent 1."""

    __tablename__ = "decks"

    filename: Mapped[str] = mapped_column(String(512), nullable=False)
    file_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    file_type: Mapped[DeckFileType] = mapped_column(Enum(DeckFileType), nullable=False)
    target_company: Mapped[str | None] = mapped_column(String(255), nullable=True)
    target_industry: Mapped[str | None] = mapped_column(String(255), nullable=True)
    raw_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    processed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    insights: Mapped[list["DeckInsight"]] = relationship(
        back_populates="deck", cascade="all, delete-orphan"
    )


class DeckInsight(UUIDPKMixin, TimestampMixin, Base):
    """Structured marketing intelligence extracted from a deck (Agent 1 output)."""

    __tablename__ = "deck_insights"

    deck_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("decks.id"), nullable=False)
    title: Mapped[str | None] = mapped_column(String(512), nullable=True)
    core_offerings: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    value_propositions: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    positioning_statements: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    messaging_themes: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    tone_descriptors: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    target_audience: Mapped[str | None] = mapped_column(Text, nullable=True)
    visual_style_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    deck: Mapped["Deck"] = relationship(back_populates="insights")


class CompetitorPost(UUIDPKMixin, TimestampMixin, Base):
    """A competitor social/marketing post collected and analyzed by Agent 2."""

    __tablename__ = "competitor_posts"

    competitor_name: Mapped[str] = mapped_column(String(255), nullable=False)
    platform: Mapped[str] = mapped_column(String(64), nullable=False)
    source_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    post_text: Mapped[str] = mapped_column(Text, nullable=False)
    published_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    topic_themes: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    hooks: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    format_pattern: Mapped[str | None] = mapped_column(String(255), nullable=True)
    raw_metadata: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    # Dedup key: hash of source_url + post_text, computed at ingest time.
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)


class GeneratedPost(UUIDPKMixin, TimestampMixin, Base):
    """An original, on-brand social post produced by Agent 3."""

    __tablename__ = "generated_posts"

    platform: Mapped[Platform] = mapped_column(Enum(Platform), nullable=False)
    post_copy: Mapped[str] = mapped_column(Text, nullable=False)
    hashtags: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    image_brief: Mapped[str | None] = mapped_column(Text, nullable=True)
    responding_to_theme: Mapped[str | None] = mapped_column(Text, nullable=True)

    source_deck_insight_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), ForeignKey("deck_insights.id"), nullable=True
    )
    source_competitor_post_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), ForeignKey("competitor_posts.id"), nullable=True
    )

    status: Mapped[PostStatus] = mapped_column(
        Enum(PostStatus), default=PostStatus.DRAFT, nullable=False
    )
    review_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Path to the sample brand-system SVG mockup, if Agent 3 generated one
    # for this specific post (see ContentGenerationAgent._write_sample_mockup).
    mockup_svg_path: Mapped[str | None] = mapped_column(String(1024), nullable=True)
