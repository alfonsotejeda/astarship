"""Application settings read from the environment."""

from functools import lru_cache

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Public, since it is in the repository: anyone could sign a token with it
DEFAULT_JWT_SECRET_KEY = "change-me-in-production-with-32-bytes-or-more"


class Settings(BaseSettings):
    """Application settings."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Astarship API"
    environment: str = "development"
    debug: bool = True
    database_url: str = "postgresql+psycopg://astarship:astarship@localhost:5432/astarship"
    cors_origins: list[str] = ["http://localhost:5173", "https://alfonsotejeda.github.io"]
    jwt_secret_key: str = DEFAULT_JWT_SECRET_KEY
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    bcrypt_rounds: int = 12
    error_webhook_url: str | None = None
    # Admin that scripts/seed_catalog.py creates on a new deployment, if both are set
    seed_admin_name: str = "Administración Astarship"
    seed_admin_email: str | None = None
    seed_admin_password: str | None = None
    # Password of the seeded guides (scripts/seed_history.py); without it no one can log in as them
    seed_guides_password: str | None = None

    @model_validator(mode="after")
    def _refuse_the_default_key_in_production(self) -> "Settings":
        """Stop production from starting with the public key: anyone could forge a token."""
        if self.environment == "production" and self.jwt_secret_key == DEFAULT_JWT_SECRET_KEY:
            raise ValueError("JWT_SECRET_KEY must be set to a secret value in production")
        return self


@lru_cache
def get_settings() -> Settings:
    """Return the cached application settings."""
    return Settings()
