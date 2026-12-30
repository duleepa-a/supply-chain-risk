"""Tests for roles, passwords and login tokens."""

from datetime import timedelta

import jwt
import pytest

from supply_risk.access.models import Label, Role, UserContext
from supply_risk.access.passwords import hash_password, verify_password
from supply_risk.access.policy import ROLE_LABELS, can_read
from supply_risk.access.tokens import InvalidTokenError, create_token, read_token

SECRET = "unit-test-secret-that-is-long-enough"
USER = UserContext("planner@orvane.example", "orvane", Role.LOGISTICS_PLANNER)


def test_every_role_has_a_policy() -> None:
    """A new role must be given explicit access."""
    assert set(ROLE_LABELS) == set(Role)


@pytest.mark.parametrize(
    ("role", "pricing", "customer"),
    [
        (Role.OPERATIONS_MANAGER, True, True),
        (Role.PROCUREMENT_MANAGER, True, False),
        (Role.LOGISTICS_PLANNER, False, False),
        (Role.SALES_MANAGER, False, True),
        (Role.ADMINISTRATOR, False, False),
    ],
)
def test_role_access_matches_plan(role: Role, pricing: bool, customer: bool) -> None:
    """Restricted labels follow the table in the project plan."""
    assert can_read(role, Label.PRICING) is pricing
    assert can_read(role, Label.CUSTOMER) is customer


def test_only_administrator_reads_unreviewed_uploads() -> None:
    """Unlabelled uploads stay hidden from everyone else."""
    readers = [role for role in Role if can_read(role, Label.UNREVIEWED)]
    assert readers == [Role.ADMINISTRATOR]


def test_password_check() -> None:
    """Only the right password for a known user passes."""
    stored = hash_password("correct")
    assert verify_password("correct", stored)
    assert not verify_password("wrong", stored)
    assert not verify_password("no-such-user", None)


def test_token_round_trip() -> None:
    """A token returns the same user it was created for."""
    token = create_token(USER, SECRET, timedelta(minutes=5))
    assert read_token(token, SECRET) == USER


def test_expired_token_is_rejected() -> None:
    """An old token no longer works."""
    token = create_token(USER, SECRET, timedelta(minutes=-1))
    with pytest.raises(InvalidTokenError):
        read_token(token, SECRET)


def test_token_with_changed_role_is_rejected() -> None:
    """A user cannot promote themselves by editing the token."""
    claims = {"sub": USER.email, "tenant": "orvane", "role": "operations_manager"}
    forged = jwt.encode(claims | {"exp": 9_999_999_999}, "x" * 32, algorithm="HS256")
    with pytest.raises(InvalidTokenError):
        read_token(forged, SECRET)


def test_token_without_expiry_is_rejected() -> None:
    """Tokens must always expire."""
    claims = {"sub": USER.email, "tenant": "orvane", "role": "sales_manager"}
    token = jwt.encode(claims, SECRET, algorithm="HS256")
    with pytest.raises(InvalidTokenError):
        read_token(token, SECRET)
