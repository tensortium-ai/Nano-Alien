# Signed firmware releases

Nano Alien publishes signed **metadata** for firmware artifacts. It does not manufacture or upload firmware binaries through the Overlord API. A release must reference an artifact produced by a real, reproducible ESP-IDF build for the exact target.

## Signing model

- Ed25519 signatures cover canonical UTF-8 JSON: keys sorted lexicographically, compact separators, no ASCII escaping.
- The manifest binds the board profile, chip target, firmware version, HTTPS artifact URL, SHA-256 digest, byte size, partition-layout identifier, optional minimum bootloader version, firmware ABI, and publication timestamp.
- The signing key is supplied at runtime using `NANO_ALIEN_FIRMWARE_SIGNING_PRIVATE_KEY_B64` (Base64-encoded 32-byte Ed25519 seed) and `NANO_ALIEN_FIRMWARE_SIGNING_KEY_ID`.
- Keep the private key in a secret manager or protected deployment secret. Never commit it to Git, put it in an image, or expose it through an API.
- `GET /v1/firmware/keys` exposes only the active public key and key ID. DRONE firmware must pin an approved public key or trust root; fetching a key over the same untrusted channel is not sufficient to establish trust.
- Releases are immutable by board profile and version. Publish a new version rather than replacing an existing release.

## API

- `POST /v1/firmware/releases` — administrator-only publication of metadata for an existing artifact.
- `GET /v1/firmware/manifest/{board_profile_id}` — latest signed manifest for a supported profile.
- `GET /v1/firmware/keys` — active Ed25519 public verification key.

Publication validates that the chip target and ABI match the registered generic board profile. Artifact URLs must use HTTPS and may not contain embedded credentials. The API does not fetch the URL; consumers download the artifact, verify its exact byte count and SHA-256 digest, then verify the Ed25519 signature over the canonical manifest before considering installation.

The generic ESP32-family profile is not an exact carrier-board definition. Before flashing, the build pipeline and device must also establish exact flash geometry, partition layout, bootloader compatibility, and board-specific pin/power constraints. A matching silicon-family identifier alone is insufficient.

## Current boundary

This is the release-metadata control plane only. No firmware binary, guessed flash offset, ESP-IDF build, USB flashing flow, OTA transport, staged rollout, or rollback is provided by these endpoints. Those capabilities require separately validated artifacts and firmware-side verification/health-check implementation.
