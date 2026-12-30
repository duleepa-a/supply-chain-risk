"""Tests for the synthetic data and its answer key."""

from dataclasses import replace
from datetime import date
from pathlib import Path

import pytest
from pypdf import PdfReader

from supply_risk.access.models import Label
from supply_risk.dataset.build import TENANTS, check_dataset
from supply_risk.dataset.consistency import find_problems
from supply_risk.dataset.documents.pdf import render_pdf
from supply_risk.dataset.scenarios import SHARED_SUB_SUPPLIER
from supply_risk.dataset.tenants.orvane import ORVANE
from supply_risk.domain.documents import Document, DocumentCategory
from supply_risk.domain.records import Component

ALL_DOCUMENTS = [item for tenant in TENANTS.values() for item in tenant.documents]


def test_dataset_matches_answer_key() -> None:
    """The shipped data has no contradictions."""
    check_dataset()


def test_wrong_answer_is_detected() -> None:
    """The check notices an incorrect expected date."""
    wrong = replace(SHARED_SUB_SUPPLIER, stock_out_date=date(2024, 5, 1))
    assert "stock-out date" in find_problems(ORVANE, wrong)[0]


def test_hidden_name_in_records_is_detected() -> None:
    """The check notices if a hidden link becomes a database record."""
    leaked = Component("CMP-X", "Panel from Eastcliff Substrates")
    tenant = replace(ORVANE, components=(*ORVANE.components, leaked))
    assert any(
        "Eastcliff" in item for item in find_problems(tenant, SHARED_SUB_SUPPLIER)
    )


def test_missing_quote_is_detected() -> None:
    """The check notices if the proof is removed from a document."""
    tenant = replace(ORVANE, documents=())
    assert len(find_problems(tenant, SHARED_SUB_SUPPLIER)) == 3


def test_contracts_mix_general_and_pricing_sections() -> None:
    """Contracts can show different sections to different roles."""
    contracts = [d for d in ALL_DOCUMENTS if d.category is DocumentCategory.CONTRACT]
    assert contracts
    for contract in contracts:
        labels = {section.label for section in contract.sections}
        assert labels == {Label.GENERAL, Label.PRICING}


@pytest.mark.parametrize("document", ALL_DOCUMENTS, ids=lambda item: item.id)
def test_pdf_contains_all_text(document: Document, tmp_path: Path) -> None:
    """Every sentence survives rendering and can be read back."""
    reader = PdfReader(render_pdf(document, tmp_path))
    text = " ".join(" ".join(page.extract_text() for page in reader.pages).split())
    for section in document.sections:
        assert section.heading in text
        assert section.body in text
