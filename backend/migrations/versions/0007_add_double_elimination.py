"""add double elimination support to tournaments and matches

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-14 16:20:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0007"
down_revision: str | Sequence[str] | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "tournaments",
        sa.Column(
            "format",
            sa.String(length=30),
            nullable=False,
            server_default="single_elimination",
        ),
    )
    op.add_column(
        "matches",
        sa.Column(
            "bracket_type",
            sa.String(length=20),
            nullable=False,
            server_default="winners",
        ),
    )
    op.add_column(
        "matches",
        sa.Column("next_match_slot", sa.Integer(), nullable=True),
    )
    op.add_column(
        "matches",
        sa.Column(
            "loser_next_match_id",
            sa.Integer(),
            sa.ForeignKey("matches.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.add_column(
        "matches",
        sa.Column("loser_next_match_slot", sa.Integer(), nullable=True),
    )
    op.create_index(
        op.f("ix_matches_loser_next_match_id"),
        "matches",
        ["loser_next_match_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_matches_loser_next_match_id"), table_name="matches")
    op.drop_column("matches", "loser_next_match_slot")
    op.drop_column("matches", "loser_next_match_id")
    op.drop_column("matches", "next_match_slot")
    op.drop_column("matches", "bracket_type")
    op.drop_column("tournaments", "format")
