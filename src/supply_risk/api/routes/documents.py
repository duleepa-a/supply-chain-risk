"""Endpoints for uploading, opening and releasing documents."""

from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from psycopg import errors
from pydantic import BaseModel

from supply_risk.access.models import Label, Role
from supply_risk.api.dependencies import CurrentUser, Documents, require_role
from supply_risk.api.schemas import PassageResponse
from supply_risk.domain.documents import DocumentCategory
from supply_risk.knowledge.parsing import UnreadableDocumentError
from supply_risk.knowledge.uploads import MAX_BYTES, UploadNotAllowedError

router = APIRouter(prefix="/documents", tags=["documents"])


class UploadResponse(BaseModel):
    """The new document and who can currently see it."""

    document_id: str
    label: str


class ReleaseRequest(BaseModel):
    """The label an administrator chose."""

    label: Label


@router.post("", status_code=status.HTTP_201_CREATED)
def upload_document(
    user: CurrentUser,
    service: Documents,
    file: Annotated[UploadFile, File()],
    title: Annotated[str, Form(min_length=3, max_length=200)],
    category: Annotated[DocumentCategory, Form()],
    label: Annotated[Label | None, Form()] = None,
    supplier_id: Annotated[str | None, Form()] = None,
) -> UploadResponse:
    """Add a PDF to the company's documents."""
    data = file.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "The file is too large")
    try:
        info = service.upload(user, data, title, category, label, supplier_id or None)
    except UploadNotAllowedError as error:
        raise HTTPException(status.HTTP_403_FORBIDDEN, str(error)) from error
    except UnreadableDocumentError as error:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)
        ) from error
    except errors.ForeignKeyViolation as error:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Unknown supplier ID"
        ) from error
    return UploadResponse(document_id=info.id, label=info.label)


@router.get("/{document_id}")
def read_document(
    document_id: str, user: CurrentUser, service: Documents
) -> list[PassageResponse]:
    """Return the sections of a document that the user may read."""
    passages = service.read(user, document_id)
    if not passages:
        # Same reply for "missing" and "hidden", so neither is revealed.
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document not found")
    return [PassageResponse.from_passage(item) for item in passages]


@router.post(
    "/{document_id}/release",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_role(Role.ADMINISTRATOR))],
)
def release_document(
    document_id: str,
    request: ReleaseRequest,
    user: CurrentUser,
    service: Documents,
) -> None:
    """Give an unreviewed document its label."""
    if not service.release(user, document_id, request.label):
        raise HTTPException(
            status.HTTP_409_CONFLICT, "No unreviewed document to release"
        )
