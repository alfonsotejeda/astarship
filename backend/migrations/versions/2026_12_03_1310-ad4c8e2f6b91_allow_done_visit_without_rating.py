"""Allow marking a visit as done before rating the activity.

Revision ID: ad4c8e2f6b91
Revises: 9f3a1c7d2e4b
Create Date: 2026-12-03 13:10:00.000000

"""

from typing import Sequence, Union

from alembic import op

revision: str = "ad4c8e2f6b91"
down_revision: Union[str, Sequence[str], None] = "9f3a1c7d2e4b"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Drop the rule that forced a rating on every done visit (RF-25)."""
    op.drop_constraint(
        op.f("ck_visits_check_visit_rating_required_if_done"), "visits", type_="check"
    )


def downgrade() -> None:
    """Restore the rule; it fails if there are done visits without a rating."""
    op.create_check_constraint(
        op.f("ck_visits_check_visit_rating_required_if_done"),
        "visits",
        "status <> 'done' OR rating IS NOT NULL",
    )
