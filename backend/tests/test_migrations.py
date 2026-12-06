"""Tests for the Alembic migrations."""

from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory

BACKEND = Path(__file__).resolve().parents[1]


def test_migrations_have_a_single_head():
    # Render runs `alembic upgrade head` on every start, and it fails with several heads. Two
    # branches that each add a migration leave two once merged; `alembic merge heads` joins them.
    config = Config(str(BACKEND / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND / "migrations"))

    heads = ScriptDirectory.from_config(config).get_heads()

    assert len(heads) == 1, f"Alembic has several heads {heads}: run `alembic merge heads`"
