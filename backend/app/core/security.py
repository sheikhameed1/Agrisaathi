"""Security helpers: Argon2id PIN hashing, opaque session tokens, and CSRF validation."""

import hashlib
import hmac
import secrets

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

_hasher = PasswordHasher(
    time_cost=2,
    memory_cost=65536,
    parallelism=2,
    hash_len=32,
    salt_len=16,
)


def hash_pin(pin: str) -> str:
    """Hash a 6-digit farmer PIN using Argon2id."""
    return _hasher.hash(pin)


def verify_pin(pin_hash: str, pin: str) -> bool:
    """Verify a PIN against an Argon2id hash in constant time."""
    try:
        return _hasher.verify(pin_hash, pin)
    except VerifyMismatchError:
        return False
    except Exception:
        return False


def generate_session_token() -> str:
    """Generate a cryptographically random opaque session token."""
    return secrets.token_urlsafe(32)


def hash_session_token(token: str) -> str:
    """Store only the SHA-256 digest of session tokens in PostgreSQL."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def generate_csrf_token() -> str:
    """Generate a random CSRF token bound to the user's session."""
    return secrets.token_urlsafe(24)


def verify_csrf_token(expected: str, provided: str | None) -> bool:
    """Constant-time CSRF token verification."""
    if not expected or not provided:
        return False
    return hmac.compare_digest(expected, provided)
