"""add request API fields

Revision ID: 8f1c2d3e4a5b
Revises: 34513b14d3d0
Create Date: 2026-12-07 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "8f1c2d3e4a5b"
down_revision: Union[str, Sequence[str], None] = "34513b14d3d0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

MODIFICATION_REQUEST_STATUSES = ("requested", "in_progress", "resolved", "denied")
NATURAL_KEY = ["itinerary_id", "tourist_id", "assignment_date", "guide_id", "request_date"]
OLD_CONSTRAINTS = {
    "pk_modification_requests": "pk_modification_requests_legacy",
    "fk_modification_requests_itinerary_id_assignments": (
        "fk_modification_requests_itinerary_id_assignments_legacy"
    ),
    "fk_modification_requests_guide_id_guides": (
        "fk_modification_requests_guide_id_guides_legacy"
    ),
    "ck_modification_requests_status": "ck_modification_requests_status_legacy",
}


def _rename_constraints(table: str, names: dict[str, str]) -> None:
    """Free the final constraint names before recreating a table (PostgreSQL only)."""
    if op.get_bind().dialect.name != "postgresql":
        return
    for old_name, new_name in names.items():
        op.execute(f'ALTER TABLE {table} RENAME CONSTRAINT {old_name} TO {new_name}')


def _status_column() -> sa.Enum:
    """Return the status column type used by the model."""
    return sa.Enum(
        *MODIFICATION_REQUEST_STATUSES,
        name="status",
        native_enum=False,
        create_constraint=True,
        length=20,
    )


def upgrade() -> None:
    """Upgrade schema."""
    op.rename_table("modification_requests", "modification_requests_legacy")
    _rename_constraints("modification_requests_legacy", OLD_CONSTRAINTS)

    op.create_table(
        "modification_requests",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("itinerary_id", sa.Integer(), nullable=False),
        sa.Column("tourist_id", sa.Integer(), nullable=False),
        sa.Column("assignment_date", sa.Date(), nullable=False),
        sa.Column("guide_id", sa.Integer(), nullable=False),
        sa.Column("request_date", sa.DateTime(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("status", _status_column(), nullable=False),
        sa.Column("result", sa.Text(), nullable=True),
        sa.Column("support_guide_id", sa.Integer(), nullable=True),
        sa.Column("new_itinerary_id", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(
            ["itinerary_id", "tourist_id", "assignment_date"],
            ["assignments.itinerary_id", "assignments.tourist_id", "assignments.assignment_date"],
            name=op.f("fk_modification_requests_itinerary_id_assignments"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["guide_id"],
            ["guides.id"],
            name=op.f("fk_modification_requests_guide_id_guides"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["support_guide_id"],
            ["guides.id"],
            name=op.f("fk_modification_requests_support_guide_id_guides"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_modification_requests")),
        sa.UniqueConstraint(
            *NATURAL_KEY, name="uq_modification_requests_assignment_handler_date"
        ),
    )
    op.execute(
        """
        INSERT INTO modification_requests (
            itinerary_id, tourist_id, assignment_date, guide_id, request_date,
            description, status, result
        )
        SELECT
            itinerary_id, tourist_id, assignment_date, guide_id, request_date,
            description, status, result
        FROM modification_requests_legacy
        """
    )
    op.drop_table("modification_requests_legacy")

    op.create_table(
        "modification_request_activities",
        sa.Column("modification_request_id", sa.Integer(), nullable=False),
        sa.Column("activity_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["modification_request_id"],
            ["modification_requests.id"],
            name=op.f(
                "fk_modification_request_activities_modification_request_id_modification_requests"
            ),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["activity_id"],
            ["activities.id"],
            name=op.f("fk_modification_request_activities_activity_id_activities"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "modification_request_id",
            "activity_id",
            name=op.f("pk_modification_request_activities"),
        ),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("modification_request_activities")

    op.rename_table("modification_requests", "modification_requests_new")
    _rename_constraints(
        "modification_requests_new",
        {
            "pk_modification_requests": "pk_modification_requests_new",
            "fk_modification_requests_itinerary_id_assignments": (
                "fk_modification_requests_itinerary_id_assignments_new"
            ),
            "fk_modification_requests_guide_id_guides": (
                "fk_modification_requests_guide_id_guides_new"
            ),
            "fk_modification_requests_support_guide_id_guides": (
                "fk_modification_requests_support_guide_id_guides_new"
            ),
            "ck_modification_requests_status": "ck_modification_requests_status_new",
        },
    )

    op.create_table(
        "modification_requests",
        sa.Column("itinerary_id", sa.Integer(), nullable=False),
        sa.Column("tourist_id", sa.Integer(), nullable=False),
        sa.Column("assignment_date", sa.Date(), nullable=False),
        sa.Column("guide_id", sa.Integer(), nullable=False),
        sa.Column("request_date", sa.DateTime(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("status", _status_column(), nullable=False),
        sa.Column("result", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(
            ["itinerary_id", "tourist_id", "assignment_date"],
            ["assignments.itinerary_id", "assignments.tourist_id", "assignments.assignment_date"],
            name=op.f("fk_modification_requests_itinerary_id_assignments"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["guide_id"],
            ["guides.id"],
            name=op.f("fk_modification_requests_guide_id_guides"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(*NATURAL_KEY, name=op.f("pk_modification_requests")),
    )
    op.execute(
        """
        INSERT INTO modification_requests (
            itinerary_id, tourist_id, assignment_date, guide_id, request_date,
            description, status, result
        )
        SELECT
            itinerary_id, tourist_id, assignment_date, guide_id, request_date,
            description, status, result
        FROM modification_requests_new
        """
    )
    op.drop_table("modification_requests_new")
