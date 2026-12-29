"""Ed25519-signed firmware manifest publication and retrieval."""
from __future__ import annotations

import base64
import json
import os
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlsplit

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from app.hardware.profiles import get_board_profile


class FirmwareSigningUnavailable(RuntimeError):
    """Raised when the runtime signing key is not safely configured."""


def _signing_material() -> tuple[Ed25519PrivateKey, str]:
    encoded = os.getenv("NANO_ALIEN_FIRMWARE_SIGNING_PRIVATE_KEY_B64", "")
    key_id = os.getenv("NANO_ALIEN_FIRMWARE_SIGNING_KEY_ID", "")
    if not encoded or not key_id or len(key_id) > 100:
        raise FirmwareSigningUnavailable("Firmware signing is not configured")
    try:
        raw = base64.b64decode(encoded, validate=True)
        if len(raw) != 32:
            raise ValueError("expected a 32-byte Ed25519 seed")
        return Ed25519PrivateKey.from_private_bytes(raw), key_id
    except (ValueError, TypeError) as exc:
        raise FirmwareSigningUnavailable("Firmware signing configuration is invalid") from exc


def canonical_manifest_bytes(manifest: dict[str, object]) -> bytes:
    """Canonical representation shared by publisher and device-side verifiers."""
    return json.dumps(
        manifest, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")


def publish_firmware_release(
    connection: Any, *, release: dict[str, object], actor: str,
    now: datetime | None = None,
) -> dict[str, object]:
    """Validate target profile, sign canonical metadata, and persist immutable release."""
    if not actor or len(actor) > 200:
        raise ValueError("actor must contain 1 to 200 characters")
    profile = get_board_profile(str(release["board_profile_id"]))
    if profile is None:
        raise ValueError("unsupported board profile")
    if release["chip_target"] != profile.chip_target or release["abi"] != profile.abi:
        raise ValueError("release chip target or ABI does not match the board profile")
    url = str(release["artifact_url"])
    parsed = urlsplit(url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("artifact URL must use HTTPS without credentials")

    private_key, key_id = _signing_material()
    published_at = now or datetime.now(timezone.utc)
    if published_at.tzinfo is None or published_at.utcoffset() is None:
        raise ValueError("now must be timezone-aware")
    manifest: dict[str, object] = {
        "schema_version": 1,
        "board_profile_id": profile.profile_id,
        "chip_target": profile.chip_target,
        "firmware_version": str(release["firmware_version"]),
        "artifact_url": url,
        "artifact_sha256": str(release["artifact_sha256"]),
        "artifact_size_bytes": int(release["artifact_size_bytes"]),
        "partition_layout_id": str(release["partition_layout_id"]),
        "min_bootloader_version": release.get("min_bootloader_version"),
        "abi": profile.abi,
        "published_at": published_at.astimezone(timezone.utc).isoformat().replace("+00:00", "Z"),
    }
    signature = base64.b64encode(private_key.sign(canonical_manifest_bytes(manifest))).decode("ascii")
    with connection.transaction():
        with connection.cursor() as cursor:
            cursor.execute(
                """INSERT INTO firmware_releases
                   (board_profile_id, firmware_version, chip_target, artifact_url,
                    artifact_sha256, artifact_size_bytes, partition_layout_id,
                    min_bootloader_version, abi, manifest, signature_b64,
                    signing_key_id, published_by, published_at)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb,
                           %s, %s, %s, %s)
                   RETURNING id""",
                (
                    profile.profile_id, manifest["firmware_version"], profile.chip_target,
                    url, manifest["artifact_sha256"], manifest["artifact_size_bytes"],
                    manifest["partition_layout_id"], manifest["min_bootloader_version"],
                    profile.abi, json.dumps(manifest, separators=(",", ":"), ensure_ascii=False),
                    signature, key_id, actor, published_at,
                ),
            )
            release_id = cursor.fetchone()[0]
            cursor.execute(
                """INSERT INTO security_audit_events
                   (actor, event_type, subject_id, metadata)
                   VALUES (%s, 'FIRMWARE.RELEASE.PUBLISHED', %s, %s::jsonb)""",
                (actor, release_id, json.dumps({
                    "board_profile_id": profile.profile_id,
                    "firmware_version": manifest["firmware_version"],
                    "signing_key_id": key_id,
                    "artifact_sha256": manifest["artifact_sha256"],
                })),
            )
    return {"release_id": str(release_id), "manifest": manifest,
            "signature": signature, "signing_key_id": key_id}


def get_latest_firmware_manifest(connection: Any, *, board_profile_id: str) -> dict[str, object] | None:
    if get_board_profile(board_profile_id) is None:
        return None
    with connection.cursor() as cursor:
        cursor.execute(
            """SELECT manifest, signature_b64, signing_key_id
               FROM firmware_releases
               WHERE board_profile_id = %s
               ORDER BY published_at DESC, id DESC LIMIT 1""",
            (board_profile_id,),
        )
        row = cursor.fetchone()
    if row is None:
        return None
    manifest = row[0]
    if isinstance(manifest, str):
        manifest = json.loads(manifest)
    return {"manifest": manifest, "signature": row[1], "signing_key_id": row[2]}


def get_firmware_signing_public_key() -> dict[str, str]:
    private_key, key_id = _signing_material()
    public_bytes = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    return {
        "signing_key_id": key_id,
        "algorithm": "Ed25519",
        "public_key_b64": base64.b64encode(public_bytes).decode("ascii"),
    }
