"""Fixtures that build a separate test database."""

from collections.abc import Callable, Iterator
from pathlib import Path

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg import sql
from psycopg_pool import ConnectionPool
from pydantic import SecretStr

from supply_risk.access.models import Role
from supply_risk.api.app import create_app
from supply_risk.config import ApiSettings, BuildSettings
from supply_risk.dataset.build import load_database, write_documents

TEST_DATABASE = "supply_risk_test"

LoginHeaders = Callable[[str, Role], dict[str, str]]


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Mark every test in this folder as an integration test."""
    folder = Path(__file__).parent
    for item in items:
        if folder in item.path.parents:
            item.add_marker(pytest.mark.integration)


@pytest.fixture(scope="session")
def build_settings(tmp_path_factory: pytest.TempPathFactory) -> BuildSettings:
    """Create the test database, load it, and return its settings."""
    main_settings = BuildSettings()
    with psycopg.connect(main_settings.admin_conninfo, autocommit=True) as conn:
        name = sql.Identifier(TEST_DATABASE)
        conn.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(name))
        conn.execute(sql.SQL("CREATE DATABASE {}").format(name))

    build_dir = tmp_path_factory.mktemp("build")
    settings = BuildSettings(db_name=TEST_DATABASE, build_dir=build_dir)
    write_documents(build_dir / "documents")
    load_database(settings)
    return settings


@pytest.fixture(scope="session")
def pool(build_settings: BuildSettings) -> Iterator[ConnectionPool]:
    """Open a one-connection pool, so leftover settings would be noticed."""
    with ConnectionPool(build_settings.app_conninfo, min_size=1, max_size=1) as opened:
        yield opened


@pytest.fixture(scope="session")
def client(build_settings: BuildSettings) -> Iterator[TestClient]:
    """Start the API against the test database."""
    # No key: tests must never call the real model.
    settings = ApiSettings(
        db_name=TEST_DATABASE, graph_namespace="test:", gemini_api_key=SecretStr("")
    )
    with TestClient(create_app(settings)) as opened:
        yield opened


@pytest.fixture(scope="session")
def login(client: TestClient, build_settings: BuildSettings) -> LoginHeaders:
    """Return a function that logs in and returns request headers."""

    def get_headers(tenant_id: str, role: Role) -> dict[str, str]:
        """Log in as one demo user."""
        form = {
            "username": f"{role.value}@{tenant_id}.example",
            "password": build_settings.demo_password.get_secret_value(),
        }
        response = client.post("/auth/login", data=form)
        response.raise_for_status()
        return {"Authorization": f"Bearer {response.json()['access_token']}"}

    return get_headers
