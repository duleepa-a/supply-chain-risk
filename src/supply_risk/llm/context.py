"""Labels model calls with the request or investigation that caused them."""

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar

_REQUEST_ID: ContextVar[str] = ContextVar("request_id", default="")


@contextmanager
def request_scope(request_id: str) -> Iterator[None]:
    """Attach an ID to every model call made inside the block."""
    token = _REQUEST_ID.set(request_id)
    try:
        yield
    finally:
        _REQUEST_ID.reset(token)


def current_request_id() -> str:
    """Return the active ID, or an empty string."""
    return _REQUEST_ID.get()
