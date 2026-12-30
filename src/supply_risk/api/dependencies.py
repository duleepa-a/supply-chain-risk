"""Shared request dependencies: settings, identity and database access."""

from collections.abc import Callable, Iterator
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from psycopg import Connection
from psycopg_pool import ConnectionPool

from supply_risk.access.models import Label, Role, UserContext
from supply_risk.access.policy import can_read
from supply_risk.access.tokens import InvalidTokenError, read_token
from supply_risk.answers.service import AnswerService
from supply_risk.config import ApiSettings
from supply_risk.database.session import user_session
from supply_risk.graph.indexer import GraphIndexer
from supply_risk.graph.service import GraphService
from supply_risk.investigation.service import InvestigationService
from supply_risk.knowledge.search import SearchService
from supply_risk.knowledge.uploads import DocumentService

_bearer = OAuth2PasswordBearer(tokenUrl="/auth/login")


def get_settings(request: Request) -> ApiSettings:
    """Return the settings the app was started with."""
    settings: ApiSettings = request.app.state.settings
    return settings


def get_pool(request: Request) -> ConnectionPool:
    """Return the shared connection pool."""
    pool: ConnectionPool = request.app.state.pool
    return pool


Settings = Annotated[ApiSettings, Depends(get_settings)]
Pool = Annotated[ConnectionPool, Depends(get_pool)]


def get_current_user(
    token: Annotated[str, Depends(_bearer)], settings: Settings
) -> UserContext:
    """Return the user from the login token, or reject the request."""
    try:
        return read_token(token, settings.jwt_secret.get_secret_value())
    except InvalidTokenError as error:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from error


CurrentUser = Annotated[UserContext, Depends(get_current_user)]


def get_session(pool: Pool, user: CurrentUser) -> Iterator[Connection]:
    """Open a database session limited to the current user."""
    with user_session(pool, user) as conn:
        yield conn


Session = Annotated[Connection, Depends(get_session)]


def require_label(label: Label) -> Callable[[UserContext], None]:
    """Build a check that refuses roles without access to a label.

    An empty list could be misread as "no orders", so refuse clearly.
    """

    def check(user: CurrentUser) -> None:
        """Refuse the request if the role cannot read the label."""
        if not can_read(user.role, label):
            raise HTTPException(
                status.HTTP_403_FORBIDDEN, f"Your role cannot read {label} data"
            )

    return check


def require_role(role: Role) -> Callable[[UserContext], None]:
    """Build a check that allows only one role."""

    def check(user: CurrentUser) -> None:
        """Refuse the request for any other role."""
        if user.role is not role:
            raise HTTPException(status.HTTP_403_FORBIDDEN, f"Only for {role}")

    return check


def get_search_service(request: Request) -> SearchService:
    """Return the shared search service."""
    service: SearchService = request.app.state.search
    return service


def get_document_service(request: Request) -> DocumentService:
    """Return the shared document service."""
    service: DocumentService = request.app.state.documents
    return service


Searches = Annotated[SearchService, Depends(get_search_service)]
Documents = Annotated[DocumentService, Depends(get_document_service)]


def get_graph_service(request: Request) -> GraphService:
    """Return the shared graph service."""
    service: GraphService = request.app.state.graph
    return service


def get_graph_indexer(request: Request) -> GraphIndexer | None:
    """Return the indexer, or None when no model key is configured."""
    indexer: GraphIndexer | None = request.app.state.indexer
    return indexer


Graphs = Annotated[GraphService, Depends(get_graph_service)]
Indexer = Annotated[GraphIndexer | None, Depends(get_graph_indexer)]


def get_investigations(request: Request) -> InvestigationService:
    """Return the investigation service, if a model is configured."""
    service: InvestigationService | None = request.app.state.investigations
    if service is None:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "No language model is configured"
        )
    return service


Investigations = Annotated[InvestigationService, Depends(get_investigations)]


def get_answers(request: Request) -> AnswerService:
    """Return the answer service, if a model is configured."""
    service: AnswerService | None = request.app.state.answers
    if service is None:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "No language model is configured"
        )
    return service


Answers = Annotated[AnswerService, Depends(get_answers)]
