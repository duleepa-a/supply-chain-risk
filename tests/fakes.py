"""A stand-in model provider that answers from the answer key."""

import re

from pydantic import BaseModel

from supply_risk.dataset.scenarios import (
    LATER_HIDDEN_LINKS,
    LATER_SUBSTITUTES,
    SHARED_SUB_SUPPLIER,
)
from supply_risk.graph.extraction import Dependency, Extraction, Substitute
from supply_risk.llm.models import ProviderReply


class AnswerKeyProvider:
    """Returns the correct extraction for whichever document it is shown."""

    def generate(
        self, model: str, system: str, prompt: str, schema: type[BaseModel]
    ) -> ProviderReply:
        """Answer an extraction request without any real model."""
        passages = dict(re.findall(r"^\[(\d+)\] (.*)$", prompt, re.M))
        dependencies = [
            Dependency(
                supplier_part=link.supplier_part_id,
                sub_part=link.sub_part,
                sub_supplier=link.sub_supplier,
                passage=int(number),
                quote=link.quote,
            )
            for link in SHARED_SUB_SUPPLIER.hidden_links + LATER_HIDDEN_LINKS
            for number, text in passages.items()
            if link.quote in text
        ]
        stated = [
            (part, old, "LP-1 and HP-1 may replace KP-1")
            for part, old in SHARED_SUB_SUPPLIER.approved_substitutes
        ]
        substitutes = [
            Substitute(part=part, replaces=old, passage=int(number), quote=quote)
            for part, old, quote in (*stated, *LATER_SUBSTITUTES)
            for number, text in passages.items()
            if quote in text
        ]
        reply = Extraction(dependencies=dependencies, substitutes=substitutes)
        return ProviderReply(reply.model_dump_json(), 10, 10)
