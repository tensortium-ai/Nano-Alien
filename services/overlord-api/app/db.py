"""Small connection dependency; pooling and readiness checks come later."""
import os
from collections.abc import Iterator

import psycopg
from fastapi import HTTPException


def database_connection() -> Iterator[psycopg.Connection]:
    database_url = os.getenv("DATABASE_URL", "")
    if not database_url:
        raise HTTPException(status_code=503, detail="Database is not configured")
    try:
        with psycopg.connect(database_url) as connection:
            yield connection
    except psycopg.OperationalError as exc:
        raise HTTPException(status_code=503, detail="Database is unavailable") from exc
