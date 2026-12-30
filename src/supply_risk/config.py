"""Application settings, read from environment variables or a .env file."""

from pathlib import Path

from psycopg.conninfo import make_conninfo
from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

DB_SCHEMA = "supply_risk"
DB_APP_USER = "supply_risk_app"
DB_ADMIN_USER = "postgres"


class DatabaseSettings(BaseSettings):
    """Database location and the restricted application login."""

    model_config = SettingsConfigDict(
        env_file=".env", env_prefix="SUPPLY_RISK_", extra="ignore"
    )

    db_host: str = "127.0.0.1"
    db_port: int = 5433
    db_name: str = "supply_risk"
    db_app_password: SecretStr
    model_dir: Path = Path(".models")

    @property
    def app_conninfo(self) -> str:
        """Return the connection string for the restricted user."""
        return self._conninfo(DB_APP_USER, self.db_app_password)

    def _conninfo(self, user: str, password: SecretStr) -> str:
        """Build a connection string for one database user."""
        return make_conninfo(
            host=self.db_host,
            port=self.db_port,
            dbname=self.db_name,
            user=user,
            password=password.get_secret_value(),
            options=f"-c search_path={DB_SCHEMA}",
        )


class ApiSettings(DatabaseSettings):
    """Settings for the API, which never receives admin credentials."""

    jwt_secret: SecretStr = Field(min_length=32)
    token_minutes: int = Field(default=60, gt=0)


class BuildSettings(DatabaseSettings):
    """Settings for the build-data command."""

    db_admin_password: SecretStr
    demo_password: SecretStr
    build_dir: Path = Path("build")

    @property
    def admin_conninfo(self) -> str:
        """Return the connection string for the admin user."""
        return self._conninfo(DB_ADMIN_USER, self.db_admin_password)
