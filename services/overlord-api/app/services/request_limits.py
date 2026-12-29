"""PostgreSQL-backed fixed-window limits for unauthenticated enrollment routes."""
import hashlib
import hmac
import os
from datetime import datetime, timezone
from typing import Any


class RequestLimitExceeded(Exception):
    """Raised when an enrollment client exceeds its configured request budget."""


def consume_request_budget(
    connection: Any,
    *,
    client_address: str,
    route: str,
    limit: int,
    window_seconds: int,
    now: datetime | None = None,
) -> None:
    """Atomically consume one per-client budget slot without persisting the IP address.

    The client address comes from the ASGI socket peer. Forwarded headers are
    intentionally ignored until a trusted-proxy configuration exists.
    """
    secret = os.getenv("NANO_ALIEN_RATE_LIMIT_SECRET", "")
    if len(secret) < 32:
        raise RuntimeError("NANO_ALIEN_RATE_LIMIT_SECRET must contain at least 32 characters")
    if not client_address or not route or limit < 1 or window_seconds < 1:
        raise ValueError("invalid request budget parameters")

    current = now or datetime.now(timezone.utc)
    if current.tzinfo is None or current.utcoffset() is None:
        raise ValueError("timestamp must be timezone-aware")
    epoch = int(current.timestamp())
    window_start = datetime.fromtimestamp(epoch - epoch % window_seconds, timezone.utc)
    identity = hmac.new(
        secret.encode("utf-8"),
        (route + chr(0) + client_address).encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()

    with connection.transaction():
        with connection.cursor() as cursor:
            cursor.execute(
                """INSERT INTO enrollment_request_buckets
                       (client_key, window_started_at, request_count)
                   VALUES (%s, %s, 1)
                   ON CONFLICT (client_key, window_started_at)
                   DO UPDATE SET request_count =
                       enrollment_request_buckets.request_count + 1
                   WHERE enrollment_request_buckets.request_count < %s
                   RETURNING request_count""",
                (identity, window_start, limit),
            )
            if cursor.fetchone() is None:
                raise RequestLimitExceeded("request budget exceeded")
