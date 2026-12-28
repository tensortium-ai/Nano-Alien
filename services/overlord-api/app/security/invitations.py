"""Cryptographic primitives for invitation tokens.

Persistence, authorization, rate limiting, and audit logging belong to the
service layer; this module deliberately handles token generation and hashing only.
"""
import hashlib
import hmac
import secrets


TOKEN_BYTES = 32


def generate_invitation_token() -> str:
    """Return a URL-safe token with 256 bits of cryptographic randomness."""
    return secrets.token_urlsafe(TOKEN_BYTES)


def hash_invitation_token(token: str) -> str:
    """Return a stable SHA-256 digest suitable for storing instead of the token."""
    if not token or len(token) > 512:
        raise ValueError("token must contain between 1 and 512 characters")
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def invitation_token_matches(candidate: str, stored_digest: str) -> bool:
    """Compare a presented token to a stored digest in constant time."""
    if not candidate or len(candidate) > 512:
        return False
    if len(stored_digest) != 64:
        return False
    try:
        int(stored_digest, 16)
    except ValueError:
        return False
    return hmac.compare_digest(hash_invitation_token(candidate), stored_digest)
