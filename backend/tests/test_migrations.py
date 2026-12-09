"""Tests for the Alembic migrations."""

import os
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, inspect

from app.core.config import get_settings

BACKEND = Path(__file__).resolve().parents[1]


def _alembic_config(database_url: str | None = None) -> Config:
    """Build an Alembic config for the project migrations, overriding the DB URL if given."""
    config = Config(str(BACKEND / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND / "migrations"))
    if database_url is not None:
        config.set_main_option("sqlalchemy.url", database_url)
    return config


def test_migrations_have_a_single_head():
    # Render runs `alembic upgrade head` on every start, and it fails with several heads. Two
    # branches that each add a migration leave two once merged; `alembic merge heads` joins them.
    config = _alembic_config()

    heads = ScriptDirectory.from_config(config).get_heads()

    assert len(heads) == 1, f"Alembic has several heads {heads}: run `alembic merge heads`"


def test_migrations_upgrade_downgrade_upgrade_cycle(tmp_path):
    """The full migration history must be reversible against a real database.

    Runs upgrade(head) -> downgrade(base) -> upgrade(head) and asserts that:
    * after downgrade(base) only the alembic_version table remains,
    * after the second upgrade(head) the domain tables exist again.

    The test is safe when the database already sits at head: the first upgrade("head")
    is a no-op, downgrade("base") strips everything down to alembic_version, and the
    second upgrade("head") recreates all domain tables cleanly. Every SQLAlchemy engine
    is disposed after use.

    Note: the historical migration 2026_10_22_1200-5c1e7a9d2b40 executes
    ALTER TABLE ... ALTER COLUMN ... DROP DEFAULT as raw SQL (op.execute), which SQLite
    does not support outside Alembic batch mode. render_as_batch does not apply to raw
    op.execute, so the full cycle is skipped on SQLite and should run for real against
    PostgreSQL (e.g. in CI via the DATABASE_URL service) where the cycle is expected
    to pass.
    """
    # Use DATABASE_URL from the environment (e.g. the PostgreSQL service in CI) when
    # available; otherwise fall back to a private SQLite file and skip, since SQLite
    # cannot execute the historical ALTER COLUMN ... DROP DEFAULT raw SQL.
    database_url = os.environ.get("DATABASE_URL")
    if not database_url or database_url.startswith("sqlite"):
        pytest.skip(
            "Full migration cycle requires a PostgreSQL DATABASE_URL. SQLite cannot "
            "execute the historical ALTER COLUMN ... DROP DEFAULT raw SQL in "
            "migration 5c1e7a9d2b40."
        )

    # get_settings() is @lru_cache and migrations/env.py reads it, so we override
    # DATABASE_URL and clear the cache before building the Alembic config, restoring
    # both afterwards so other tests are not affected.
    previous_url = os.environ.get("DATABASE_URL")
    os.environ["DATABASE_URL"] = database_url
    get_settings.cache_clear()

    try:
        config = _alembic_config(database_url)

        engine = create_engine(database_url)
        command.upgrade(config, "head")
        inspect(engine)
        engine.dispose()

        command.downgrade(config, "base")
        engine = create_engine(database_url)
        inspector = inspect(engine)
        tables_after_downgrade = set(inspector.get_table_names())
        engine.dispose()

        command.upgrade(config, "head")
        engine = create_engine(database_url)
        inspector = inspect(engine)
        tables_after_second_upgrade = set(inspector.get_table_names())
        engine.dispose()

    finally:
        if previous_url is None:
            os.environ.pop("DATABASE_URL", None)
        else:
            os.environ["DATABASE_URL"] = previous_url
        get_settings.cache_clear()

    # alembic_version is the only table Alembic creates by itself.
    assert tables_after_downgrade == {"alembic_version"}, (
        f"got {sorted(tables_after_downgrade)}"
    )

    expected_domain_tables = {"categories", "packages", "itineraries", "alembic_version"}
    assert expected_domain_tables.issubset(tables_after_second_upgrade), (
        f"Expected domain tables {sorted(expected_domain_tables)} after second upgrade(head), "
        f"got: {sorted(tables_after_second_upgrade)}"
    )
