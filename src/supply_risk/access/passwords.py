"""Password hashing."""

from pwdlib import PasswordHash

_hasher = PasswordHash.recommended()
_UNKNOWN_USER_HASH = _hasher.hash("no-such-user")


def hash_password(password: str) -> str:
    """Return a salted hash of a password."""
    return _hasher.hash(password)


def verify_password(password: str, stored_hash: str | None) -> bool:
    """Check a password, taking similar time when the user is unknown."""
    matches = _hasher.verify(password, stored_hash or _UNKNOWN_USER_HASH)
    return matches and stored_hash is not None
