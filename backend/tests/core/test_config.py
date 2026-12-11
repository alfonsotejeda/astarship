"""Tests for the application settings."""

import pytest
from pydantic import ValidationError

from app.core.config import DEFAULT_JWT_SECRET_KEY, Settings


def test_production_refuses_the_default_jwt_key():
    with pytest.raises(ValidationError, match="JWT_SECRET_KEY"):
        Settings(_env_file=None, environment="production", jwt_secret_key=DEFAULT_JWT_SECRET_KEY)


def test_production_starts_with_its_own_jwt_key():
    settings = Settings(_env_file=None, environment="production", jwt_secret_key="a" * 64)

    assert settings.jwt_secret_key == "a" * 64


def test_development_keeps_the_default_jwt_key():
    settings = Settings(
        _env_file=None, environment="development", jwt_secret_key=DEFAULT_JWT_SECRET_KEY
    )

    assert settings.jwt_secret_key == DEFAULT_JWT_SECRET_KEY
