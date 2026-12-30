"""Tests for labelling, chunking, fusion and PDF parsing."""

from pathlib import Path

import pytest

from supply_risk.access.models import Label
from supply_risk.dataset.documents.pdf import render_pdf
from supply_risk.dataset.tenants.orvane import ORVANE
from supply_risk.knowledge.chunking import build_chunks, split_text
from supply_risk.knowledge.fusion import fuse
from supply_risk.knowledge.labeling import combine_labels, rule_label
from supply_risk.knowledge.models import ParsedSection
from supply_risk.knowledge.parsing import UnreadableDocumentError, parse_pdf


@pytest.mark.parametrize(
    ("heading", "body", "expected"),
    [
        ("3. Unit prices", "See annex.", Label.PRICING),
        ("Late-delivery penalties", "A credit applies.", Label.PRICING),
        ("Summary", "Each unit costs USD 142.", Label.PRICING),
        ("Summary", "Each unit costs $ 9.", Label.PRICING),
        ("Customer orders", "Two are open.", Label.CUSTOMER),
        ("Customer orders", "Worth EUR 5.", Label.UNREVIEWED),
        ("Delivery schedule", "Within 21 days.", None),
    ],
)
def test_rule_label(heading: str, body: str, expected: Label | None) -> None:
    """Sensitive headings and money amounts are recognised."""
    assert rule_label(heading, body) == expected


@pytest.mark.parametrize("document", list(Label))
@pytest.mark.parametrize("rule", [None, *Label])
def test_rules_never_loosen_a_label(document: Label, rule: Label | None) -> None:
    """The result keeps every restriction or hides the chunk."""
    result = combine_labels(document, rule)
    for restriction in {document, rule} - {None, Label.GENERAL}:
        assert result in (restriction, Label.UNREVIEWED)


def test_chunks_never_cross_sections() -> None:
    """Each chunk has exactly one section and label."""
    sections = [ParsedSection("Terms", "Ship fast."), ParsedSection("Prices", "Low.")]
    chunks = build_chunks(sections, Label.GENERAL)
    assert [(c.section, c.label) for c in chunks] == [
        ("Terms", Label.GENERAL),
        ("Prices", Label.PRICING),
    ]


def test_long_text_is_split_without_losing_words() -> None:
    """Every piece respects the limit, including one very long sentence."""
    text = "One two three. " * 10 + "word " * 25
    pieces = split_text(text, max_words=10)
    assert all(len(piece.split()) <= 10 for piece in pieces)
    assert " ".join(pieces).split() == text.split()


def test_fusion_favours_items_in_both_lists() -> None:
    """Agreement between searches beats one high rank."""
    assert fuse([["a", "b", "c"], ["d", "b"]])[0] == "b"


def test_parsing_recovers_sections(tmp_path: Path) -> None:
    """A rendered contract parses back into the same sections."""
    for document in ORVANE.documents:
        parsed = parse_pdf(render_pdf(document, tmp_path).read_bytes())
        assert [(s.heading, s.body) for s in parsed] == [
            (s.heading, s.body) for s in document.sections
        ]


def test_non_pdf_is_rejected() -> None:
    """Other files raise a clear error."""
    with pytest.raises(UnreadableDocumentError):
        parse_pdf(b"not a pdf")
