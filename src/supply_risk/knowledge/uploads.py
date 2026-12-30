"""User actions that add, open and release documents."""

from datetime import date
from uuid import uuid4

from psycopg_pool import ConnectionPool

from supply_risk.access.models import Label, UserContext
from supply_risk.access.policy import can_read
from supply_risk.database import audit
from supply_risk.database.session import user_session
from supply_risk.domain.documents import DocumentCategory
from supply_risk.knowledge import store
from supply_risk.knowledge.embeddings import Embedder
from supply_risk.knowledge.ingestion import index_pdf
from supply_risk.knowledge.models import Passage
from supply_risk.knowledge.store import DocumentInfo

MAX_BYTES = 5 * 1024 * 1024


class UploadNotAllowedError(Exception):
    """Raised when a role may not give a document the chosen label."""


class DocumentService:
    """Handles documents on behalf of one user at a time."""

    def __init__(self, pool: ConnectionPool, embedder: Embedder) -> None:
        self._pool = pool
        self._embedder = embedder

    def upload(
        self,
        user: UserContext,
        data: bytes,
        title: str,
        category: DocumentCategory,
        label: Label | None,
        supplier_id: str | None = None,
    ) -> DocumentInfo:
        """Index a new document. Without a label it waits for review."""
        chosen = label or Label.UNREVIEWED
        if chosen is not Label.UNREVIEWED and not can_read(user.role, chosen):
            raise UploadNotAllowedError(f"Your role cannot upload {chosen} documents")

        document_id = f"UPL-{uuid4().hex[:10].upper()}"
        info = DocumentInfo(
            id=document_id,
            title=title,
            category=category.value,
            label=chosen.value,
            supplier_id=supplier_id,
            issued_on=date.today(),
            file_name=f"{document_id}.pdf",
        )
        with user_session(self._pool, user) as conn:
            info = index_pdf(conn, self._embedder, user.tenant_id, info, data)
            detail = {"document": info.id, "label": info.label}
            audit.record(conn, user, "upload", detail)
        return info

    def read(self, user: UserContext, document_id: str) -> list[Passage]:
        """Return the permitted sections of a document."""
        with user_session(self._pool, user) as conn:
            passages = store.read_document(conn, document_id)
            detail = {"document": document_id, "chunks": [p.id for p in passages]}
            audit.record(conn, user, "view_document", detail)
        return passages

    def release(self, user: UserContext, document_id: str, label: Label) -> bool:
        """Label an unreviewed document. Return whether it changed."""
        with user_session(self._pool, user) as conn:
            changed = store.release_document(conn, document_id, label.value)
            if changed:
                detail = {"document": document_id, "label": label.value}
                audit.record(conn, user, "release", detail)
        return changed
