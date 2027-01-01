"""Inputs, model reply schemas and outcomes of an investigation."""

from datetime import date
from enum import StrEnum

from pydantic import BaseModel, Field


class Kind(StrEnum):
    """What stopped working."""

    SUPPLIER = "supplier"
    PORT = "port"


class Disruption(BaseModel):
    """What happened. company names the supplier or the port."""

    kind: Kind = Kind.SUPPLIER
    company: str = Field(min_length=2, max_length=200)
    duration_days: int = Field(gt=0, le=365)
    as_of: date
    description: str = Field(default="", max_length=1000)


class Mode(StrEnum):
    """Which workflow to run. The single agent is the baseline."""

    MULTI_AGENT = "multi_agent"
    SINGLE_AGENT = "single_agent"


class Outcome(StrEnum):
    """What the evidence supports doing."""

    MONITOR = "monitor"
    ACT = "act"
    NEEDS_INFORMATION = "needs_information"


class Task(BaseModel):
    """Work the orchestrator gives to one specialist."""

    agent: str = Field(description="impact, supplier_evidence, sourcing or logistics")
    question: str
    reason: str


class Plan(BaseModel):
    """The orchestrator's next tasks."""

    tasks: list[Task]


class Finding(BaseModel):
    """A statement backed by tool results."""

    statement: str
    kind: str = Field(description="fact, estimate or assumption")
    evidence_ids: list[str]


class Step(BaseModel):
    """One move of an agent: call a tool, or finish with findings."""

    action: str = Field(description="A tool name, or finish")
    argument: str = Field(description="The tool's argument, or empty")
    findings: list[Finding] = Field(description="Only when action is finish")


class Check(BaseModel):
    """One tool call the critic wants made."""

    tool: str
    argument: str
    reason: str


class Review(BaseModel):
    """The critic's verdict."""

    approved: bool
    gaps: list[Check] = Field(description="Tool calls still missing")
