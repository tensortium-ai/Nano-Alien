"""PostgreSQL integration test for the signed firmware release registry."""
import base64
import os
from pathlib import Path
from uuid import uuid4

import psycopg
import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from app.migrate import apply_migrations
from app.services.firmware import (
    canonical_manifest_bytes,
    get_latest_firmware_manifest,
    publish_firmware_release,
)


@pytest.fixture
def firmware_database():
    database_url = os.getenv("TEST_DATABASE_URL")
    if not database_url:
        pytest.skip("TEST_DATABASE_URL is not configured")
    schema = f"firmware_test_{uuid4().hex}"
    with psycopg.connect(database_url, autocommit=True) as admin:
        admin.execute(f'CREATE SCHEMA "{schema}"')
        try:
            with psycopg.connect(database_url) as connection:
                connection.execute(f'SET search_path TO "{schema}"')
                migrations = Path(__file__).resolve().parents[1] / "migrations"
                apply_migrations(connection, migrations)
                yield connection
        finally:
            admin.execute(f'DROP SCHEMA "{schema}" CASCADE')


def test_firmware_release_round_trips_signed_manifest(
    firmware_database, monkeypatch
):
    private_key = Ed25519PrivateKey.generate()
    monkeypatch.setenv(
        "NANO_ALIEN_FIRMWARE_SIGNING_PRIVATE_KEY_B64",
        base64.b64encode(private_key.private_bytes_raw()).decode("ascii"),
    )
    monkeypatch.setenv("NANO_ALIEN_FIRMWARE_SIGNING_KEY_ID", "integration-test-key")

    release = {
        "board_profile_id": "esp32-s3-generic",
        "firmware_version": "0.2.0",
        "chip_target": "esp32s3",
        "artifact_url": "https://firmware.example.test/releases/drone-0.2.0.bin",
        "artifact_sha256": "b" * 64,
        "artifact_size_bytes": 600000,
        "partition_layout_id": "esp32s3-drone-v1",
        "min_bootloader_version": "1.0.0",
        "abi": "nano-alien-drone-v1",
    }

    published = publish_firmware_release(
        firmware_database, release=release, actor="integration-test"
    )
    retrieved = get_latest_firmware_manifest(
        firmware_database, board_profile_id="esp32-s3-generic"
    )

    assert retrieved is not None
    assert retrieved["manifest"] == published["manifest"]
    assert retrieved["signature"] == published["signature"]
    assert retrieved["signing_key_id"] == "integration-test-key"
    private_key.public_key().verify(
        base64.b64decode(retrieved["signature"]),
        canonical_manifest_bytes(retrieved["manifest"]),
    )
    assert firmware_database.execute(
        "SELECT count(*) FROM security_audit_events WHERE event_type = 'FIRMWARE.RELEASE.PUBLISHED'"
    ).fetchone()[0] == 1
