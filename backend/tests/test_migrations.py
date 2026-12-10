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

# The migration cycle drops every table of the database it runs on, so it only runs when this
# variable names a throwaway PostgreSQL database. It never reads DATABASE_URL: a developer who
# exports it to run the API would lose their data on a plain `pytest`.
MIGRATIONS_TEST_URL_VAR = "MIGRATIONS_TEST_DATABASE_URL"


def _alembic_config(database_url: str | None = None) -> Config:
    """Build an Alembic config for the project migrations, overriding the DB URL if given."""
    config = Config(str(BACKEND / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND / "migrations"))
    if database_url is not None:
        config.set_main_option("sqlalchemy.url", database_url)
    return config


def _table_names(database_url: str) -> set[str]:
    engine = create_engine(database_url)
    try:
        return set(inspect(engine).get_table_names())
    finally:
        engine.dispose()


def test_migrations_have_a_single_head():
    # Render runs `alembic upgrade head` on every start, and it fails with several heads. Two
    # branches that each add a migration leave two once merged; `alembic merge heads` joins them.
    config = _alembic_config()

    heads = ScriptDirectory.from_config(config).get_heads()

    assert len(heads) == 1, f"Alembic has several heads {heads}: run `alembic merge heads`"


def test_migrations_upgrade_downgrade_upgrade_cycle():
    """The full migration history must be reversible against a real database.

    Runs upgrade(head) -> downgrade(base) -> upgrade(head) and asserts that:
    * after downgrade(base) only the alembic_version table remains,
    * after the second upgrade(head) the domain tables exist again.

    It DROPS EVERY TABLE of the database it runs on, so it is opt-in: it runs only when
    MIGRATIONS_TEST_DATABASE_URL names a throwaway PostgreSQL database (CI's migrations job
    sets it). SQLite cannot run it: the historical migration 5c1e7a9d2b40 executes
    ALTER TABLE ... ALTER COLUMN ... DROP DEFAULT as raw SQL, which batch mode does not cover.
    """
    database_url = os.environ.get(MIGRATIONS_TEST_URL_VAR)
    if not database_url or database_url.startswith("sqlite"):
        pytest.skip(
            f"Set {MIGRATIONS_TEST_URL_VAR} to a throwaway PostgreSQL database to run the "
            "migration cycle; it drops every table."
        )

    # migrations/env.py takes the URL from get_settings(), which reads DATABASE_URL and is
    # cached, so point both at the test database and restore them afterwards.
    previous_url = os.environ.get("DATABASE_URL")
    os.environ["DATABASE_URL"] = database_url
    get_settings.cache_clear()

    try:
        config = _alembic_config(database_url)

        command.upgrade(config, "head")
        command.downgrade(config, "base")
        tables_after_downgrade = _table_names(database_url)

        command.upgrade(config, "head")
        tables_after_second_upgrade = _table_names(database_url)
    finally:
        if previous_url is None:
            os.environ.pop("DATABASE_URL", None)
        else:
            os.environ["DATABASE_URL"] = previous_url
        get_settings.cache_clear()

    # alembic_version is the only table Alembic creates by itself.
    assert tables_after_downgrade == {"alembic_version"}, f"got {sorted(tables_after_downgrade)}"

    expected_domain_tables = {"categories", "packages", "itineraries", "alembic_version"}
    assert expected_domain_tables.issubset(tables_after_second_upgrade), (
        f"Expected domain tables {sorted(expected_domain_tables)} after second upgrade(head), "
        f"got: {sorted(tables_after_second_upgrade)}"
    )
