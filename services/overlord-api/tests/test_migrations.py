from pathlib import Path

import pytest

from app.migrate import (
    MigrationError,
    discover_migrations,
    migration_checksum,
)


def test_discover_migrations_returns_numeric_order(tmp_path: Path):
    (tmp_path / "0002_second.sql").write_text("SELECT 2;")
    (tmp_path / "0001_first.sql").write_text("SELECT 1;")

    assert [p.name for p in discover_migrations(tmp_path)] == [
        "0001_first.sql",
        "0002_second.sql",
    ]


def test_discover_migrations_rejects_unversioned_sql(tmp_path: Path):
    (tmp_path / "init.sql").write_text("SELECT 1;")

    with pytest.raises(MigrationError, match="Invalid migration filename"):
        discover_migrations(tmp_path)


def test_discover_migrations_rejects_empty_migration(tmp_path: Path):
    (tmp_path / "0001_empty.sql").write_text("  \n")

    with pytest.raises(MigrationError, match="Migration is empty"):
        discover_migrations(tmp_path)


def test_checksum_changes_when_migration_changes(tmp_path: Path):
    migration = tmp_path / "0001_example.sql"
    migration.write_text("SELECT 1;")
    original = migration_checksum(migration)
    migration.write_text("SELECT 2;")

    assert migration_checksum(migration) != original
