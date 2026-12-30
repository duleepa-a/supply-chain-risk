"""Login and identity endpoints."""

from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel

from supply_risk.access.models import Label, Role
from supply_risk.access.passwords import verify_password
from supply_risk.access.policy import allowed_labels
from supply_risk.access.tokens import create_token
from supply_risk.api.dependencies import CurrentUser, Pool, Settings
from supply_risk.database.users import find_user

router = APIRouter(prefix="/auth", tags=["auth"])


class TokenResponse(BaseModel):
    """A signed login token."""

    access_token: str
    token_type: str = "bearer"


class ProfileResponse(BaseModel):
    """The current user and what they may read."""

    email: str
    tenant_id: str
    role: Role
    labels: list[Label]


@router.post("/login")
def login(
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
    pool: Pool,
    settings: Settings,
) -> TokenResponse:
    """Exchange an email and password for a token."""
    with pool.connection() as conn:
        user = find_user(conn, form.username)

    valid = verify_password(form.password, user.password_hash if user else None)
    if user is None or not valid:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong email or password")

    token = create_token(
        user.to_context(),
        settings.jwt_secret.get_secret_value(),
        timedelta(minutes=settings.token_minutes),
    )
    return TokenResponse(access_token=token)


@router.get("/me")
def read_profile(user: CurrentUser) -> ProfileResponse:
    """Return the current user's identity and access."""
    return ProfileResponse(
        email=user.email,
        tenant_id=user.tenant_id,
        role=user.role,
        labels=sorted(allowed_labels(user.role)),
    )
