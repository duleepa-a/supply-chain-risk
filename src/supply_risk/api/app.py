"""Creates the FastAPI application."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from psycopg_pool import ConnectionPool

from supply_risk.api.routes import auth, operations
from supply_risk.config import ApiSettings


def create_app(settings: ApiSettings | None = None) -> FastAPI:
    """Build the API with its routes and connection pool."""
    app_settings = settings or ApiSettings()  # type: ignore[call-arg]

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        """Open the connection pool on start and close it on stop."""
        with ConnectionPool(app_settings.app_conninfo, open=False) as pool:
            pool.wait(timeout=10)
            app.state.settings = app_settings
            app.state.pool = pool
            yield

    app = FastAPI(title="Supply Chain Risk Intelligence", lifespan=lifespan)
    app.include_router(auth.router)
    app.include_router(operations.router)
    return app
