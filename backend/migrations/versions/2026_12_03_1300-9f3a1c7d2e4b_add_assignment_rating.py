"""Add the tourist's rating and comment to assignments.

Revision ID: 9f3a1c7d2e4b
Revises: 6e2f90589cfe
Create Date: 2026-12-03 13:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "9f3a1c7d2e4b"
down_revision: Union[str, Sequence[str], None] = "6e2f90589cfe"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Store how the tourist rated the trip and their optional comment."""
    op.add_column("assignments", sa.Column("rating", sa.Integer(), nullable=True))
    op.add_column("assignments", sa.Column("comment", sa.String(length=500), nullable=True))
    op.create_check_constraint(
        op.f("ck_assignments_check_assignment_rating"),
        "assignments",
        "rating BETWEEN 1 AND 5",
    )


def downgrade() -> None:
    """Remove the trip rating and comment."""
    op.drop_constraint(
        op.f("ck_assignments_check_assignment_rating"), "assignments", type_="check"
    )
    op.drop_column("assignments", "comment")
    op.drop_column("assignments", "rating")
