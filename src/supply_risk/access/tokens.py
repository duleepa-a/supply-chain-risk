"""Signed login tokens that carry the user's tenant and role."""

from datetime import UTC, datetime, timedelta

import jwt

from supply_risk.access.models import Role, UserContext

_ALGORITHM = "HS256"
_REQUIRED_CLAIMS = ["sub", "tenant", "role", "exp"]


class InvalidTokenError(Exception):
    """Raised when a token is expired, altered or malformed."""


def create_token(user: UserContext, secret: str, lifetime: timedelta) -> str:
    """Create a signed token for a verified user."""
    claims = {
        "sub": user.email,
        "tenant": user.tenant_id,
        "role": user.role.value,
        "exp": datetime.now(UTC) + lifetime,
    }
    return jwt.encode(claims, secret, algorithm=_ALGORITHM)


def read_token(token: str, secret: str) -> UserContext:
    """Verify a token and return the user it belongs to."""
    try:
        claims = jwt.decode(
            token,
            secret,
            algorithms=[_ALGORITHM],
            options={"require": _REQUIRED_CLAIMS},
        )
        return UserContext(claims["sub"], claims["tenant"], Role(claims["role"]))
    except (jwt.InvalidTokenError, ValueError) as error:
        raise InvalidTokenError("Invalid or expired token") from error
