"""Real PostgreSQL migration smoke tests (enabled by TEST_DATABASE_URL)."""
import os
from pathlib import Path
from uuid import uuid4

import psycopg
import pytest
from psycopg import sql

from app.migrate import MigrationError, apply_migrations


@pytest.fixture
def isolated_schema():
    database_url = os.getenv("TEST_DATABASE_URL")
    if not database_url:
        pytest.skip("TEST_DATABASE_URL is not configured")
    schema = f"migration_test_{uuid4().hex}"
    with psycopg.connect(database_url, autocommit=True) as connection:
        connection.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
        connection.execute(
            sql.SQL("SET search_path TO {}").format(sql.Identifier(schema))
        )
        try:
            yield connection
        finally:
            connection.execute("SET search_path TO public")
            connection.execute(
                sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema))
            )


def test_all_migrations_apply_idempotently_and_enforce_core_constraints(isolated_schema):
    connection = isolated_schema
    migrations = Path(__file__).resolve().parents[1] / "migrations"

    first = apply_migrations(connection, migrations)
    second = apply_migrations(connection, migrations)

    assert first == [
        "0001_identity_enrollment.sql",
        "0002_device_enrollment_challenges.sql",
        "0003_enrollment_request_limits.sql",
        "0004_node_credentials.sql",
        "0005_firmware_releases.sql",
    ]
    assert second == []

    tables = {
        row[0]
        for row in connection.execute(
            "SELECT tablename FROM pg_tables WHERE schemaname = current_schema()"
        ).fetchall()
    }
    assert {
        "schema_migrations",
        "node_invitations",
        "nodes",
        "node_scopes",
        "security_audit_events",
        "node_enrollment_challenges",
        "enrollment_request_buckets",
        "node_credentials",
        "firmware_releases",
    } <= tables

    with pytest.raises(psycopg.errors.CheckViolation):
        with connection.transaction():
            connection.execute(
                """INSERT INTO nodes (hardware_profile_id, transport)
                   VALUES ('esp32-s3-generic', 'satellite')"""
            )


def test_applied_migration_checksum_drift_is_rejected(isolated_schema, tmp_path):
    connection = isolated_schema
    source = Path(__file__).resolve().parents[1] / "migrations"
    migration_dir = tmp_path / "migrations"
    migration_dir.mkdir()
    for migration in sorted(source.glob("*.sql")):
        (migration_dir / migration.name).write_bytes(migration.read_bytes())

    apply_migrations(connection, migration_dir)
    first = migration_dir / "0001_identity_enrollment.sql"
    first.write_text(first.read_text(encoding="utf-8") + "\n-- changed after apply\n")

    with pytest.raises(MigrationError, match="Applied migration was modified"):
        apply_migrations(connection, migration_dir)
