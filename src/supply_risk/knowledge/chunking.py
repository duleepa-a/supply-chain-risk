"""Cuts sections into chunks. A chunk never crosses a section."""

import re

from supply_risk.access.models import Label
from supply_risk.knowledge.labeling import combine_labels, rule_label
from supply_risk.knowledge.models import Chunk, ParsedSection

MAX_WORDS = 180


def build_chunks(sections: list[ParsedSection], label: Label) -> list[Chunk]:
    """Label each section and split the long ones."""
    chunks: list[Chunk] = []
    for section in sections:
        rule = rule_label(section.heading, section.body)
        for content in split_text(section.body):
            chunks.append(
                Chunk(
                    position=len(chunks),
                    section=section.heading,
                    content=content,
                    label=combine_labels(label, rule),
                    rule_label=rule,
                )
            )
    return chunks


def split_text(text: str, max_words: int = MAX_WORDS) -> list[str]:
    """Split text between sentences into pieces of limited length."""
    pieces: list[str] = []
    words: list[str] = []
    for sentence in re.split(r"(?<=[.!?])\s+", text.strip()):
        new_words = sentence.split()
        if words and len(words) + len(new_words) > max_words:
            pieces.append(" ".join(words))
            words = []
        words += new_words
        while len(words) > max_words:
            pieces.append(" ".join(words[:max_words]))
            words = words[max_words:]
    if words:
        pieces.append(" ".join(words))
    return pieces
