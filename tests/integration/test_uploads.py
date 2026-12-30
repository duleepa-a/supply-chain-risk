"""Tests for uploading and releasing documents."""

from datetime import date
from pathlib import Path

import pytest
from conftest import LoginHeaders
from fastapi.testclient import TestClient

from supply_risk.access.models import Label, Role
from supply_risk.dataset.documents.pdf import render_pdf
from supply_risk.domain.documents import Document, DocumentCategory, Section
from supply_risk.knowledge.uploads import MAX_BYTES


@pytest.fixture
def contract(tmp_path: Path) -> bytes:
    """Return a small contract PDF with one sensitive section."""
    document = Document(
        id="NEW-CON",
        title="Supply Contract: Zephyr",
        category=DocumentCategory.CONTRACT,
        issued_on=date(2024, 3, 1),
        sections=(
            Section("Delivery schedule", "Zephyr delivers within 9 days."),
            Section("Unit prices", "The unit price of ZP-9 is USD 77.00."),
        ),
    )
    return render_pdf(document, tmp_path).read_bytes()


def upload(
    client: TestClient,
    headers: dict[str, str],
    data: bytes,
    **fields: str,
) -> tuple[int, dict]:
    """Upload a PDF and return the status and body."""
    form = {"title": "Zephyr contract", "category": "contract", **fields}
    files = {"file": ("z.pdf", data, "application/pdf")}
    response = client.post("/documents", data=form, files=files, headers=headers)
    return response.status_code, response.json()


def sections(client: TestClient, headers: dict[str, str], document_id: str) -> list:
    """Return the section names a user can open."""
    response = client.get(f"/documents/{document_id}", headers=headers)
    return [item["section"] for item in response.json()] if response.is_success else []


def test_unlabelled_upload_waits_for_review(
    client: TestClient, login: LoginHeaders, contract: bytes
) -> None:
    """Only the administrator sees it, and release keeps prices restricted."""
    admin = login("orvane", Role.ADMINISTRATOR)
    planner = login("orvane", Role.LOGISTICS_PLANNER)
    buyer = login("orvane", Role.PROCUREMENT_MANAGER)

    status, body = upload(client, planner, contract)
    document_id = body["document_id"]
    assert (status, body["label"]) == (201, "unreviewed")
    assert sections(client, buyer, document_id) == []
    assert len(sections(client, admin, document_id)) == 2

    url = f"/documents/{document_id}/release"
    other_admin = login("tessmark", Role.ADMINISTRATOR)
    general = {"label": "general"}
    assert client.post(url, json=general, headers=planner).status_code == 403
    assert client.post(url, json=general, headers=other_admin).status_code == 409
    assert client.post(url, json=general, headers=admin).status_code == 204
    assert client.post(url, json=general, headers=admin).status_code == 409

    assert sections(client, planner, document_id) == ["Delivery schedule"]
    assert len(sections(client, buyer, document_id)) == 2


def test_wrong_general_label_is_tightened(
    client: TestClient, login: LoginHeaders, contract: bytes
) -> None:
    """The heading rule protects prices in a mislabelled upload."""
    buyer = login("orvane", Role.PROCUREMENT_MANAGER)
    planner = login("orvane", Role.LOGISTICS_PLANNER)
    _, body = upload(client, buyer, contract, label=Label.GENERAL)
    assert sections(client, planner, body["document_id"]) == ["Delivery schedule"]


@pytest.mark.parametrize(
    ("role", "label"),
    [
        (Role.LOGISTICS_PLANNER, Label.PRICING),
        (Role.PROCUREMENT_MANAGER, Label.CUSTOMER),
        (Role.ADMINISTRATOR, Label.PRICING),
    ],
)
def test_role_cannot_upload_labels_it_cannot_read(
    client: TestClient,
    login: LoginHeaders,
    contract: bytes,
    role: Role,
    label: Label,
) -> None:
    """Upload permission follows read permission."""
    status, _ = upload(client, login("orvane", role), contract, label=label)
    assert status == 403


def test_bad_uploads_are_refused(
    client: TestClient, login: LoginHeaders, contract: bytes
) -> None:
    """Broken, oversized and wrongly referenced files are rejected."""
    headers = login("orvane", Role.PROCUREMENT_MANAGER)
    assert upload(client, headers, b"junk")[0] == 422
    assert upload(client, headers, b"x" * (MAX_BYTES + 1))[0] == 413
    assert upload(client, headers, contract, supplier_id="SUP-NO")[0] == 422


def test_uploads_stay_inside_their_tenant(
    client: TestClient, login: LoginHeaders, contract: bytes
) -> None:
    """Another company cannot search or open an uploaded file."""
    buyer = login("orvane", Role.PROCUREMENT_MANAGER)
    _, body = upload(client, buyer, contract, label=Label.GENERAL)
    other = login("tessmark", Role.OPERATIONS_MANAGER)

    params = {"question": "Zephyr delivery and price", "limit": 20}
    results = client.get("/search", params=params, headers=other).json()
    assert "Zephyr" not in str(results)
    assert sections(client, other, body["document_id"]) == []
