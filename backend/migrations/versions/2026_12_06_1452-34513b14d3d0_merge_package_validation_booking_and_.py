"""merge package validation, booking and submitted date heads

Revision ID: 34513b14d3d0
Revises: a3f5c8e2d1b4, 1e726d8ac289, c7b4e1a9d3f2
Create Date: 2026-12-06 14:52:39.572823

"""
from typing import Sequence, Union



# revision identifiers, used by Alembic.
revision: str = '34513b14d3d0'
down_revision: Union[str, Sequence[str], None] = ('a3f5c8e2d1b4', '1e726d8ac289', 'c7b4e1a9d3f2')
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
