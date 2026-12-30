"""Creates the FastAPI application."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from importlib.resources import files
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from langgraph.checkpoint.postgres import PostgresSaver
from psycopg_pool import ConnectionPool

from supply_risk.answers.service import AnswerService
from supply_risk.api.routes import (
    answers,
    audit,
    auth,
    documents,
    graph,
    investigations,
    operations,
    search,
)
from supply_risk.config import ApiSettings
from supply_risk.database.checkpoints import checkpoint_pool
from supply_risk.graph.connect import create_driver
from supply_risk.graph.indexer import GraphIndexer
from supply_risk.graph.service import GraphService
from supply_risk.graph.store import GraphStore
from supply_risk.investigation.factory import create_investigations
from supply_risk.knowledge.embeddings import LocalEmbedder
from supply_risk.knowledge.reranking import LocalReranker
from supply_risk.knowledge.search import SearchService
from supply_risk.knowledge.uploads import DocumentService
from supply_risk.llm.factory import create_language_model
from supply_risk.world.feeds import EventFeeds


def create_app(settings: ApiSettings | None = None) -> FastAPI:
    """Build the API with its routes and connection pool."""
    app_settings = settings or ApiSettings()  # type: ignore[call-arg]

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        """Load the models and open the pool, then close it on stop."""
        embedder = LocalEmbedder(app_settings.model_dir)
        reranker = LocalReranker(app_settings.model_dir)
        with (
            ConnectionPool(app_settings.app_conninfo, open=False) as pool,
            create_driver(app_settings) as driver,
            checkpoint_pool(app_settings.app_conninfo) as saved,
        ):
            pool.wait(timeout=10)
            app.state.settings = app_settings
            app.state.pool = pool
            app.state.search = SearchService(pool, embedder, reranker)
            app.state.documents = DocumentService(pool, embedder)
            store = GraphStore(driver, app_settings.graph_namespace)
            app.state.graph = GraphService(pool, store)
            app.state.indexer = None
            app.state.investigations = None
            app.state.answers = None
            if app_settings.gemini_api_key.get_secret_value():
                model = create_language_model(app_settings, pool)
                app.state.indexer = GraphIndexer(pool, store, model)
                app.state.answers = AnswerService(
                    pool,
                    app.state.search,
                    embedder,
                    model,
                    app_settings.answer_cache_threshold,
                    app_settings.answer_cache_enabled,
                )
                app.state.investigations = create_investigations(
                    pool,
                    app.state.graph,
                    app.state.search,
                    model,
                    PostgresSaver(saved),
                    feeds=EventFeeds(cache_dir=Path(".event_cache")),
                )
            yield

    app = FastAPI(title="Supply Chain Risk Intelligence", lifespan=lifespan)
    app.include_router(auth.router)
    app.include_router(operations.router)
    app.include_router(search.router)
    app.include_router(documents.router)
    app.include_router(audit.router)
    app.include_router(graph.router)
    app.include_router(investigations.router)
    app.include_router(answers.router)

    static = files("supply_risk.api") / "static"
    page = (static / "index.html").read_text("utf-8")
    dashboard = (static / "dashboard.html").read_text("utf-8")

    @app.get("/", include_in_schema=False)
    def read_page() -> HTMLResponse:
        """Serve the demo page."""
        return HTMLResponse(page)

    @app.get("/dashboard", include_in_schema=False)
    def read_dashboard() -> HTMLResponse:
        """Serve the usage dashboard."""
        return HTMLResponse(dashboard)

    return app
