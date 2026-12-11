"""Add cities, the city of each attraction and the city of each package's destination.

The generator offers a package the activities of its own city, so attractions and packages
pick the city from a list instead of typing it. Both columns are nullable: what was
registered before keeps working as until now.

Existing rows are linked only when it is certain:
- a package whose destination is exactly the name of a city;
- an attraction whose address ends with ", <city>".
Everything else stays without a city. No city is created from text.

Revision ID: c4d7e9a1b2f3
Revises: ed37cfcbb143
Create Date: 2026-12-11 19:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "c4d7e9a1b2f3"
down_revision: Union[str, Sequence[str], None] = "ed37cfcbb143"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

CITIES = ["La Habana", "Trinidad", "Viñales"]


def upgrade() -> None:
    """Create the cities, link attractions and packages to them and fill what is certain."""
    op.create_table(
        "cities",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_cities")),
        sa.UniqueConstraint("name", name=op.f("uq_cities_name")),
    )
    for table in ("attractions", "packages"):
        op.add_column(table, sa.Column("city_id", sa.Integer(), nullable=True))
        op.create_foreign_key(
            op.f(f"fk_{table}_city_id_cities"),
            table,
            "cities",
            ["city_id"],
            ["id"],
            onupdate="CASCADE",
            ondelete="RESTRICT",
        )

    connection = op.get_bind()
    for name in CITIES:
        connection.execute(
            sa.text("INSERT INTO cities (name) VALUES (:name) ON CONFLICT (name) DO NOTHING"),
            {"name": name},
        )
    connection.execute(
        sa.text(
            "UPDATE packages SET city_id = "
            "(SELECT cities.id FROM cities WHERE cities.name = packages.destination)"
        )
    )
    connection.execute(
        sa.text(
            "UPDATE attractions SET city_id = "
            "(SELECT cities.id FROM cities "
            "WHERE attractions.address LIKE '%, ' || cities.name "
            "ORDER BY cities.id LIMIT 1)"
        )
    )


def downgrade() -> None:
    """Drop the links and the cities; the destinations keep their text."""
    for table in ("packages", "attractions"):
        op.drop_constraint(op.f(f"fk_{table}_city_id_cities"), table, type_="foreignkey")
        op.drop_column(table, "city_id")
    op.drop_table("cities")
