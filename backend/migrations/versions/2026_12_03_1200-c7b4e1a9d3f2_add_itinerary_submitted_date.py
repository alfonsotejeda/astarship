"""Add submitted_date to itineraries.

Revision ID: c7b4e1a9d3f2
Revises: 5afa7dc20b17
Create Date: 2026-12-03 12:00:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c7b4e1a9d3f2"
down_revision: Union[str, Sequence[str], None] = "5afa7dc20b17"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add the date when a guide sent the itinerary to review."""
    op.add_column("itineraries", sa.Column("submitted_date", sa.Date(), nullable=True))


def downgrade() -> None:
    """Remove the submission date."""
    op.drop_column("itineraries", "submitted_date")
