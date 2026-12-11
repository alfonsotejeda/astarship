"""require observations for rejected activity validations

Revision ID: b7c1e2f3a4d5
Revises: ed37cfcbb143
Create Date: 2026-12-11 18:00:00.000000

"""

from typing import Sequence, Union

from alembic import op

revision: str = "b7c1e2f3a4d5"
down_revision: Union[str, Sequence[str], None] = "ed37cfcbb143"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Rejections recorded before the invariant was enforced have no observations;
    # stamp a placeholder so the constraint can be added without losing the rows.
    op.execute(
        "UPDATE activity_validations SET observations = 'Motivo no registrado' "
        "WHERE result = 'rejected' "
        "AND (observations IS NULL OR trim(observations) = '')"
    )
    op.create_check_constraint(
        op.f("ck_activity_validations_observations_required_when_rejected"),
        "activity_validations",
        "result <> 'rejected' OR (observations IS NOT NULL "
        "AND trim(observations) <> '')",
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint(
        op.f("ck_activity_validations_observations_required_when_rejected"),
        "activity_validations",
        type_="check",
    )
