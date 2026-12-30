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


class GraphSettings(DatabaseSettings):
    """Settings for the knowledge graph and the language model."""

    neo4j_uri: str = "bolt://127.0.0.1:7687"
    neo4j_password: SecretStr
    graph_namespace: str = ""
    gemini_api_key: SecretStr = SecretStr("")
    small_model: str = "gemini-3.1-flash-lite"
    large_model: str = "gemini-3.8-flash"
    small_requests_per_minute: int = Field(default=10, gt=0)
    large_requests_per_minute: int = Field(default=4, gt=0)
    small_requests_per_day: int = Field(default=480, gt=0)
    large_requests_per_day: int = Field(default=18, gt=0)
    llm_cache_dir: Path = Path(".llm_cache")
    answer_cache_enabled: bool = True
    answer_cache_threshold: float = Field(default=0.8, gt=0, le=1)


class ApiSettings(GraphSettings):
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
