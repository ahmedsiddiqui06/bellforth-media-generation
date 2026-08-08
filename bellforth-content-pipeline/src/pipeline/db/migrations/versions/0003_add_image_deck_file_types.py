"""add png/jpg/jpeg to deckfiletype enum

Revision ID: 0003_add_image_deck_file_types
Revises: 0002_add_mockup_svg_path
Create Date: 2026-08-08
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0003_add_image_deck_file_types"
down_revision: Union[str, None] = "0002_add_mockup_svg_path"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        # Postgres enums are a real native type -- new labels must be added
        # explicitly. SQLite stores this column as plain text with no CHECK
        # constraint (SQLAlchemy's Enum type defaults to create_constraint=
        # False), so nothing is needed there.
        #
        # Note: on Postgres < 12, ALTER TYPE ... ADD VALUE cannot run inside
        # a transaction block. If this migration fails with that error on an
        # older server, run each statement below manually outside Alembic.
        for value in ("PNG", "JPG", "JPEG"):
            op.execute(f"ALTER TYPE deckfiletype ADD VALUE IF NOT EXISTS '{value}'")


def downgrade() -> None:
    # Postgres doesn't support removing enum values without recreating the
    # type; intentionally a no-op (this migration is purely additive).
    pass
