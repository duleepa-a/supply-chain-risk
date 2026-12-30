"""The single place that defines which role may read which label."""

from supply_risk.access.models import Label, Role

ROLE_LABELS: dict[Role, frozenset[Label]] = {
    Role.OPERATIONS_MANAGER: frozenset({Label.GENERAL, Label.PRICING, Label.CUSTOMER}),
    Role.PROCUREMENT_MANAGER: frozenset({Label.GENERAL, Label.PRICING}),
    Role.LOGISTICS_PLANNER: frozenset({Label.GENERAL}),
    Role.SALES_MANAGER: frozenset({Label.GENERAL, Label.CUSTOMER}),
    Role.ADMINISTRATOR: frozenset({Label.GENERAL, Label.UNREVIEWED}),
}


def allowed_labels(role: Role) -> frozenset[Label]:
    """Return the labels a role may read."""
    return ROLE_LABELS[role]


def can_read(role: Role, label: Label) -> bool:
    """Return whether a role may read a label."""
    return label in allowed_labels(role)
