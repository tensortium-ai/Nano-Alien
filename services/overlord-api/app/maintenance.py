"""Operational maintenance tasks for the Overlord database."""
from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from typing import Any

import psycopg

DEFAULT_RETENTION_HOURS = 24
DEFAULT_BATCH_SIZE = 5_000
MAX_RETENTION_HOURS = 24 * 365


def prune_request_buckets(
    connection: Any,
    *,
    retention_hours: int = DEFAULT_RETENTION_HOURS,
    batch_size: int = DEFAULT_BATCH_SIZE,
    now: datetime | None = None,
) -> int:
    """Delete expired rate-limit buckets in bounded, independently committed batches."""
    if not 1 <= retention_hours <= MAX_RETENTION_HOURS:
        raise ValueError("retention_hours must be between 1 and 8760")
    if not 1 <= batch_size <= 50_000:
        raise ValueError("batch_size must be between 1 and 50000")

    current = now or datetime.now(timezone.utc)
    if current.tzinfo is None or current.utcoffset() is None:
        raise ValueError("timestamp must be timezone-aware")
    cutoff = current - timedelta(hours=retention_hours)
    deleted_total = 0

    while True:
        with connection.transaction():
            cursor = connection.execute(
                """
                WITH expired AS (
                    SELECT ctid
                    FROM enrollment_request_buckets
                    WHERE window_started_at < %s
                    ORDER BY window_started_at
                    LIMIT %s
                    FOR UPDATE SKIP LOCKED
                )
                DELETE FROM enrollment_request_buckets AS buckets
                USING expired
                WHERE buckets.ctid = expired.ctid
                RETURNING 1
                """,
                (cutoff, batch_size),
            )
            deleted = len(cursor.fetchall())
        deleted_total += deleted
        if deleted < batch_size:
            return deleted_total


def main() -> None:
    database_url = os.getenv("DATABASE_URL", "")
    if not database_url:
        raise SystemExit("DATABASE_URL must be configured for maintenance")
    try:
        retention_hours = int(
            os.getenv("NANO_ALIEN_RATE_LIMIT_RETENTION_HOURS", str(DEFAULT_RETENTION_HOURS))
        )
        batch_size = int(os.getenv("NANO_ALIEN_MAINTENANCE_BATCH_SIZE", str(DEFAULT_BATCH_SIZE)))
    except ValueError as exc:
        raise SystemExit("Maintenance settings must be integers") from exc

    with psycopg.connect(database_url) as connection:
        deleted = prune_request_buckets(
            connection, retention_hours=retention_hours, batch_size=batch_size
        )
    print(f"Deleted {deleted} expired enrollment request buckets")


if __name__ == "__main__":
    main()
