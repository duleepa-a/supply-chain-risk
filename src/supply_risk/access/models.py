"""Roles, data labels and the identity attached to every request."""

from dataclasses import dataclass
from enum import StrEnum


class Label(StrEnum):
    """Sensitivity of a record, document or section."""

    GENERAL = "general"
    PRICING = "pricing"
    CUSTOMER = "customer"
    UNREVIEWED = "unreviewed"


class Role(StrEnum):
    """Job role of a user within one company."""

    OPERATIONS_MANAGER = "operations_manager"
    PROCUREMENT_MANAGER = "procurement_manager"
    LOGISTICS_PLANNER = "logistics_planner"
    SALES_MANAGER = "sales_manager"
    ADMINISTRATOR = "administrator"


@dataclass(frozen=True, slots=True)
class UserContext:
    """Verified identity of the person making a request."""

    email: str
    tenant_id: str
    role: Role
