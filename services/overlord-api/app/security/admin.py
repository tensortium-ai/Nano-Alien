"""Bootstrap administrator bearer-token authentication."""
import hmac
import os

from fastapi import Header, HTTPException, status


def require_admin(authorization: str | None = Header(default=None)) -> str:
    """Authenticate the configured bootstrap admin token; fail closed if unset.

    This single-operator credential is a bootstrap mechanism, not a substitute
    for the planned multi-user identity provider and scoped RBAC.
    """
    expected = os.getenv("NANO_ALIEN_ADMIN_TOKEN", "")
    if not expected:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Administrator authentication is not configured",
        )
    scheme, _, supplied = (authorization or "").partition(" ")
    if scheme.lower() != "bearer" or not supplied or not hmac.compare_digest(supplied, expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid administrator credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return "bootstrap-admin"
