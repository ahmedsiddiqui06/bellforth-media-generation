"""add mockup_svg_path to generated_posts

Revision ID: 0002_add_mockup_svg_path
Revises: 0001_initial
Create Date: 2026-08-08
"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0002_add_mockup_svg_path"
down_revision: Union[str, None] = "0001_initial"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "generated_posts", sa.Column("mockup_svg_path", sa.String(1024), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("generated_posts", "mockup_svg_path")
