import base64
import json
import uuid

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from app.services.firmware import (
    canonical_manifest_bytes,
    get_firmware_signing_public_key,
    publish_firmware_release,
)


class Cursor:
    def __init__(self):
        self.result = (uuid.uuid4(),)
        self.calls = []

    def execute(self, query, params):
        self.calls.append((query, params))

    def fetchone(self):
        return self.result


class Connection:
    def __init__(self):
        self.cursor_value = Cursor()
        self.committed = False

    class _Transaction:
        def __init__(self, parent):
            self.parent = parent

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            self.parent.committed = exc_type is None
            return False

    def transaction(self):
        return self._Transaction(self)

    class _CursorContext:
        def __init__(self, parent):
            self.parent = parent

        def __enter__(self):
            return self.parent.cursor_value

        def __exit__(self, exc_type, exc, tb):
            return False

    def cursor(self):
        return self._CursorContext(self)


@pytest.fixture
def signing_key(monkeypatch):
    private = Ed25519PrivateKey.generate()
    raw = private.private_bytes_raw()
    monkeypatch.setenv(
        "NANO_ALIEN_FIRMWARE_SIGNING_PRIVATE_KEY_B64",
        base64.b64encode(raw).decode("ascii"),
    )
    monkeypatch.setenv("NANO_ALIEN_FIRMWARE_SIGNING_KEY_ID", "test-key-2026")
    return private


def release(**overrides):
    values = {
        "board_profile_id": "esp32-s3-generic",
        "firmware_version": "0.1.0",
        "chip_target": "esp32s3",
        "artifact_url": "https://firmware.example.test/releases/drone-0.1.0.bin",
        "artifact_sha256": "a" * 64,
        "artifact_size_bytes": 524288,
        "partition_layout_id": "esp32s3-drone-v1",
        "min_bootloader_version": "1.0.0",
        "abi": "nano-alien-drone-v1",
    }
    return values | overrides


def test_publish_signs_canonical_manifest_and_stores_audit(monkeypatch, signing_key):
    connection = Connection()
    result = publish_firmware_release(
        connection, release=release(), actor="bootstrap-admin"
    )

    manifest = result["manifest"]
    signature = base64.b64decode(result["signature"])
    signing_key.public_key().verify(signature, canonical_manifest_bytes(manifest))
    assert result["signing_key_id"] == "test-key-2026"
    assert manifest["artifact_sha256"] == "a" * 64
    assert connection.committed
    assert len(connection.cursor_value.calls) == 2
    assert "FIRMWARE.RELEASE.PUBLISHED" in connection.cursor_value.calls[1][0]
    assert "private" not in json.dumps(result).lower()


def test_public_key_endpoint_exposes_only_raw_public_key(signing_key):
    public = get_firmware_signing_public_key()
    decoded = base64.b64decode(public["public_key_b64"])
    assert public["algorithm"] == "Ed25519"
    assert len(decoded) == 32
    assert decoded == signing_key.public_key().public_bytes_raw()


@pytest.mark.parametrize(
    "changes",
    [
        {"board_profile_id": "unknown-board"},
        {"chip_target": "esp32"},
        {"abi": "incompatible-abi"},
        {"artifact_url": "http://firmware.example.test/image.bin"},
        {"artifact_url": "https://user:pass@firmware.example.test/image.bin"},
    ],
)
def test_publish_rejects_unsupported_or_incompatible_release(changes, signing_key):
    with pytest.raises(ValueError):
        publish_firmware_release(
            Connection(), release=release(**changes), actor="bootstrap-admin"
        )


def test_signing_fails_closed_when_key_missing(monkeypatch):
    monkeypatch.delenv("NANO_ALIEN_FIRMWARE_SIGNING_PRIVATE_KEY_B64", raising=False)
    monkeypatch.delenv("NANO_ALIEN_FIRMWARE_SIGNING_KEY_ID", raising=False)
    with pytest.raises(Exception, match="not configured"):
        get_firmware_signing_public_key()
