"""require rejection reason for rejected bookings

Revision ID: 6e2f90589cfe
Revises: 8f1c2d3e4a5b
Create Date: 2026-12-07 09:08:22.708696

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = '6e2f90589cfe'
down_revision: Union[str, Sequence[str], None] = '8f1c2d3e4a5b'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Rejected bookings persisted before the invariant was enforced have no reason;
    # stamp a placeholder so the constraint can be added without losing the rows.
    op.execute(
        "UPDATE bookings SET rejection_reason = 'Motivo no registrado' "
        "WHERE status = 'rejected' "
        "AND (rejection_reason IS NULL OR trim(rejection_reason) = '')"
    )
    op.create_check_constraint(
        op.f('ck_bookings_rejection_reason_required_when_rejected'),
        'bookings',
        "status <> 'rejected' OR (rejection_reason IS NOT NULL "
        "AND trim(rejection_reason) <> '')",
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint(
        op.f('ck_bookings_rejection_reason_required_when_rejected'),
        'bookings',
        type_='check',
    )
