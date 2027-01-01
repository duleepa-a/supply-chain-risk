"""A scripted model that behaves like a sensible set of agents."""

import re

from fakes import AnswerKeyProvider
from pydantic import BaseModel

from supply_risk.investigation.models import Finding, Plan, Review, Step, Task
from supply_risk.llm.models import ProviderReply

_CALL = re.compile(r"^\[(\d+-\d+\.\d+)\] (\w+)\((.*)\)$", re.M)


def _reply(value: BaseModel) -> ProviderReply:
    """Wrap a model object as a provider reply."""
    return ProviderReply(value.model_dump_json(), 10, 10)


def _owner(gap: str) -> str:
    """Pick the specialist for a missing check."""
    if "notices" in gap:
        return "supplier_evidence"
    if "shipment" in gap or "shipping" in gap:
        return "logistics"
    return "sourcing" if "substitute" in gap or "candidate" in gap else "impact"


def _plan(prompt: str) -> Plan:
    """Start broadly, then give out whatever is still missing."""
    missing = prompt.split("Still missing:\n")[1]
    if missing == "not yet checked":
        questions = [("impact", "Measure the impact"), ("supplier_evidence", "Docs")]
        if "Disrupted port:" in prompt:
            questions.append(("logistics", "Check the held shipments"))
    else:
        questions = [
            (_owner(gap), gap) for gap in re.findall(r"^- (.*)$", missing, re.M)
        ]
    return Plan(tasks=[Task(agent=a, question=q, reason="next") for a, q in questions])


def _step(prompt: str) -> Step:
    """Call the next useful tool, or finish."""
    company = re.search(r"Disrupted company: (.*)", prompt)[1]
    task = re.search(r"Your task: (.*)", prompt)[1]
    tools = re.findall(r"^- (\w+):", prompt, re.M)
    components = sorted(set(re.findall(r"CMP-[A-Z0-9]+", prompt)))
    affected = re.findall(r"'([A-Z]+-\d+)': 'CMP-", prompt)
    named = re.findall(r"substitutes for (\S+)$", task)
    candidates = re.findall(r"Check candidate (\S+)$", task)
    for listed in re.findall(r"Approved substitutes for \S+: \[(.*)\]", prompt):
        candidates += re.findall(r"'([^']+)'", listed)

    is_port = "This is a port" in prompt
    wanted = []
    if "find_shipments" in tools and is_port:
        wanted.append(("find_shipments", company))
        held = re.findall(r"^(SHP-\d+): .*'status': 'held'", prompt, re.M)
        if "shipping_options" in tools:
            wanted += [("shipping_options", item) for item in held]
    if "shipping_options" in tools:
        asked = re.findall(r"Check shipping options of ([A-Z]+-\d+)", task)
        wanted += [("shipping_options", item) for item in asked]
    if "stock_cover" in tools:
        if not is_port:
            wanted.append(("trace_impact", company))
        wanted += [("stock_cover", item) for item in components]
    if "read_notices" in tools:
        wanted.append(("read_notices", company))
    if "find_substitutes" in tools:
        parts = named or ([] if task.startswith("Check") else affected)
        wanted += [("find_substitutes", part) for part in parts]
        wanted += [("check_candidate", part) for part in candidates]
        if "shipping_options" in tools:
            wanted += [("shipping_options", part) for part in candidates]
    elif "search_documents" in tools and "stock_cover" not in tools:
        wanted.append(("search_documents", company))

    done = _CALL.findall(prompt)
    made = {(name, argument) for _, name, argument in done}
    for name, argument in wanted:
        if (name, argument) not in made:
            return Step(action=name, argument=argument, findings=[])
    ids = [item[0] for item in done]
    supported = Finding(statement=f"{task}: done", kind="fact", evidence_ids=ids)
    invented = Finding(statement="Invented", kind="fact", evidence_ids=["9-9.9"])
    return Step(action="finish", argument="", findings=[supported, invented])


class ScriptedAgents(AnswerKeyProvider):
    """Answers extraction, planning, agent steps and reviews."""

    def generate(
        self, model: str, system: str, prompt: str, schema: type[BaseModel]
    ) -> ProviderReply:
        """Reply according to the schema asked for."""
        if schema is Plan:
            return _reply(_plan(prompt))
        if schema is Step:
            return _reply(_step(prompt))
        if schema is Review:
            return _reply(Review(approved=True, gaps=[]))
        return super().generate(model, system, prompt, schema)


class IdleAgents(ScriptedAgents):
    """Agents that finish at once without checking anything."""

    def generate(
        self, model: str, system: str, prompt: str, schema: type[BaseModel]
    ) -> ProviderReply:
        """Never call a tool."""
        if schema is Step:
            return _reply(Step(action="finish", argument="", findings=[]))
        return super().generate(model, system, prompt, schema)
