"""Seed the base catalog: the activity types and the starting categories.

Without them no package can have categories and no activity can be described, and the app
has no screen to create them (#360). The frontend knows the types by these three codes.

Rows that already exist are left alone, so it also runs on a database filled by hand.

Revision ID: ed37cfcbb143
Revises: ad4c8e2f6b91
Create Date: 2026-12-11 17:03:15.590900

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "ed37cfcbb143"
down_revision: Union[str, Sequence[str], None] = "ad4c8e2f6b91"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

ACTIVITY_TYPES = [("visita", "Visita"), ("excursion", "Excursión"), ("taller", "Taller")]
CATEGORIES = ["Cultura", "Gastronomía", "Naturaleza", "Historia"]


def upgrade() -> None:
    """Insert the activity types and categories that are missing."""
    connection = op.get_bind()
    for code, name in ACTIVITY_TYPES:
        connection.execute(
            sa.text(
                "INSERT INTO activity_types (code, name) VALUES (:code, :name) "
                "ON CONFLICT (code) DO NOTHING"
            ),
            {"code": code, "name": name},
        )
    for name in CATEGORIES:
        connection.execute(
            sa.text("INSERT INTO categories (name) VALUES (:name) ON CONFLICT (name) DO NOTHING"),
            {"name": name},
        )


def downgrade() -> None:
    """Remove the seeded rows that nothing uses; the ones in use stay."""
    connection = op.get_bind()
    for code, _ in ACTIVITY_TYPES:
        connection.execute(
            sa.text(
                "DELETE FROM activity_types WHERE code = :code "
                "AND NOT EXISTS (SELECT 1 FROM activities WHERE activity_type_code = :code) "
                "AND NOT EXISTS (SELECT 1 FROM proportion_types WHERE activity_type_code = :code)"
            ),
            {"code": code},
        )
    for name in CATEGORIES:
        connection.execute(
            sa.text(
                "DELETE FROM categories c WHERE c.name = :name "
                "AND NOT EXISTS (SELECT 1 FROM activities WHERE category_id = c.id) "
                "AND NOT EXISTS (SELECT 1 FROM coverage WHERE category_id = c.id) "
                "AND NOT EXISTS (SELECT 1 FROM proportion_categories WHERE category_id = c.id)"
            ),
            {"name": name},
        )
