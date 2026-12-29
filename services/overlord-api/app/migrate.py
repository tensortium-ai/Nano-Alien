"""Apply ordered SQL migrations with PostgreSQL locking and drift detection."""
from __future__ import annotations

import hashlib
import os
import re
from pathlib import Path

import psycopg

_MIGRATION_NAME = re.compile(r"^(\d{4})_[a-z0-9_]+\.sql$")
_LOCK_ID = 0x4E414E4F414C4945  # "NANOALIE"


class MigrationError(RuntimeError):
    """Raised when the migration set is unsafe or inconsistent."""


def discover_migrations(directory: Path) -> list[Path]:
    migrations: list[Path] = []
    versions: set[str] = set()
    for path in sorted(directory.glob("*.sql")):
        match = _MIGRATION_NAME.fullmatch(path.name)
        if match is None:
            raise MigrationError(f"Invalid migration filename: {path.name}")
        version = match.group(1)
        if version in versions:
            raise MigrationError(f"Duplicate migration version: {version}")
        versions.add(version)
        if not path.read_text(encoding="utf-8").strip():
            raise MigrationError(f"Migration is empty: {path.name}")
        migrations.append(path)
    return migrations


def migration_checksum(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def apply_migrations(connection: psycopg.Connection, directory: Path) -> list[str]:
    """Apply all pending migrations atomically; refuse edits to applied files."""
    migrations = discover_migrations(directory)
    applied_now: list[str] = []
    with connection.transaction():
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version TEXT PRIMARY KEY,
                filename TEXT NOT NULL,
                checksum CHAR(64) NOT NULL,
                applied_at TIMESTAMPTZ NOT NULL DEFAULT now()
            )
            """
        )
        connection.execute("SELECT pg_advisory_xact_lock(%s)", (_LOCK_ID,))
        rows = connection.execute(
            "SELECT version, checksum FROM schema_migrations"
        ).fetchall()
        applied = {version: checksum.strip() for version, checksum in rows}

        for path in migrations:
            version = path.name[:4]
            checksum = migration_checksum(path)
            if version in applied:
                if applied[version] != checksum:
                    raise MigrationError(
                        f"Applied migration was modified: {path.name}"
                    )
                continue

            connection.execute(path.read_text(encoding="utf-8"))
            connection.execute(
                """
                INSERT INTO schema_migrations (version, filename, checksum)
                VALUES (%s, %s, %s)
                """,
                (version, path.name, checksum),
            )
            applied_now.append(path.name)
    return applied_now


def main() -> None:
    database_url = os.getenv("DATABASE_URL", "")
    if not database_url:
        raise SystemExit("DATABASE_URL must be configured to run migrations")
    migrations_dir = Path(__file__).resolve().parent.parent / "migrations"
    with psycopg.connect(database_url) as connection:
        applied = apply_migrations(connection, migrations_dir)
    if applied:
        print("Applied migrations: " + ", ".join(applied))
    else:
        print("Database schema is already up to date")


if __name__ == "__main__":
    main()
