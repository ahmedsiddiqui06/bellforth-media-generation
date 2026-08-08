"""initial schema: decks, deck_insights, competitor_posts, generated_posts

Revision ID: 0001_initial
Revises:
Create Date: 2026-08-07
"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

from pipeline.db.models import GUID

# revision identifiers, used by Alembic.
revision: str = "0001_initial"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "decks",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("filename", sa.String(512), nullable=False),
        sa.Column("file_path", sa.String(1024), nullable=False),
        sa.Column("file_type", sa.Enum("PPTX", "PDF", name="deckfiletype"), nullable=False),
        sa.Column("target_company", sa.String(255), nullable=True),
        sa.Column("target_industry", sa.String(255), nullable=True),
        sa.Column("raw_text", sa.Text(), nullable=True),
        sa.Column("processed", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "deck_insights",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("deck_id", GUID(), sa.ForeignKey("decks.id"), nullable=False),
        sa.Column("title", sa.String(512), nullable=True),
        sa.Column("core_offerings", sa.JSON(), nullable=False),
        sa.Column("value_propositions", sa.JSON(), nullable=False),
        sa.Column("positioning_statements", sa.JSON(), nullable=False),
        sa.Column("messaging_themes", sa.JSON(), nullable=False),
        sa.Column("tone_descriptors", sa.JSON(), nullable=False),
        sa.Column("target_audience", sa.Text(), nullable=True),
        sa.Column("visual_style_notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "competitor_posts",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("competitor_name", sa.String(255), nullable=False),
        sa.Column("platform", sa.String(64), nullable=False),
        sa.Column("source_url", sa.String(1024), nullable=True),
        sa.Column("post_text", sa.Text(), nullable=False),
        sa.Column("published_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("topic_themes", sa.JSON(), nullable=False),
        sa.Column("hooks", sa.JSON(), nullable=False),
        sa.Column("format_pattern", sa.String(255), nullable=True),
        sa.Column("raw_metadata", sa.JSON(), nullable=False),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_competitor_posts_content_hash", "competitor_posts", ["content_hash"], unique=True
    )

    op.create_table(
        "generated_posts",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column(
            "platform", sa.Enum("LINKEDIN", "TWITTER", "FACEBOOK", name="platform"), nullable=False
        ),
        sa.Column("post_copy", sa.Text(), nullable=False),
        sa.Column("hashtags", sa.JSON(), nullable=False),
        sa.Column("image_brief", sa.Text(), nullable=True),
        sa.Column("responding_to_theme", sa.Text(), nullable=True),
        sa.Column(
            "source_deck_insight_id", GUID(), sa.ForeignKey("deck_insights.id"), nullable=True
        ),
        sa.Column(
            "source_competitor_post_id",
            GUID(),
            sa.ForeignKey("competitor_posts.id"),
            nullable=True,
        ),
        sa.Column(
            "status",
            sa.Enum("DRAFT", "APPROVED", "REJECTED", "PUBLISHED", name="poststatus"),
            nullable=False,
            server_default="DRAFT",
        ),
        sa.Column("review_notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("generated_posts")
    op.drop_index("ix_competitor_posts_content_hash", table_name="competitor_posts")
    op.drop_table("competitor_posts")
    op.drop_table("deck_insights")
    op.drop_table("decks")
    sa.Enum(name="deckfiletype").drop(op.get_bind(), checkfirst=True)
    sa.Enum(name="platform").drop(op.get_bind(), checkfirst=True)
    sa.Enum(name="poststatus").drop(op.get_bind(), checkfirst=True)
