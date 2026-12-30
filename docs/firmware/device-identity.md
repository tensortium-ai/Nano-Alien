# DRONE device identity and enrollment cryptography

The Overlord enrollment protocol uses Ed25519 proof-of-possession. The DRONE
implementation uses Espressif's \`espressif/libsodium\` component rather than
relying on mbedTLS Ed25519 support or implementing cryptography locally.

## Enrollment wire contract

The Overlord exposes two public enrollment endpoints:

1. \`POST /v1/nodes/enrollment/challenge\` accepts \`invitation_token\` and
   \`public_key\`. The public key is 32 raw bytes encoded as unpadded URL-safe
   Base64 (43 characters).
2. \`POST /v1/nodes/enrollment/complete\` accepts \`invitation_token\`,
   \`challenge\`, \`signature\`, \`hardware_profile_id\`, \`transport\`, and
   optional \`firmware_version\`. The challenge is 32 bytes encoded as
   unpadded URL-safe Base64 (43 characters); the detached signature is 64
   bytes encoded the same way (86 characters).

The device signs exactly these bytes:

1. ASCII \`NANO-ALIEN-DEVICE-ENROLLMENT-V1\` followed by one NUL byte.
2. The 32 raw bytes decoded from the Overlord's URL-safe Base64 challenge.
3. SHA-256 of the invitation token's UTF-8 bytes.

This matches
\`services/overlord-api/app/security/proof_of_possession.py\` and
\`services/overlord-api/app/schemas/device_enrollment.py\`.

The DRONE identity module provides challenge decoding, public-key/signature
encoding, Ed25519 key generation, and canonical proof signing. Challenge
decoding rejects padded, malformed, non-canonical, and wrong-length values.

## Persistent identity storage

A dedicated encrypted-NVS storage implementation now exists behind
\`CONFIG_NANO_ALIEN_ENABLE_PERSISTENT_IDENTITY\`, which defaults to disabled.
It requires an exact-board profile, both board and NVS-key-protection
validation attestations, runtime Secure Boot and flash encryption, a
flash-encrypted \`data,nvs_keys\` partition with pre-provisioned keys, and a
separate \`data,nvs\` identity partition.

The implementation:

- Creates a versioned Ed25519 identity record only when no record exists.
- Reads NVS encryption keys; it never generates or replaces them.
- Commits and reads back a new record before reporting success.
- Validates record metadata and regenerates the Ed25519 public keypair from
  its seed before accepting the stored record.
- Rejects missing, corrupt, unsupported, or existing records without silently
  generating or replacing an identity.
- Wipes temporary key material used during record validation.

All current silicon-family profiles remain ineligible. No board-specific
partition table or flash geometry is assumed, and the boot path does not yet
call the storage API. The feature is not enabled on any supported target.
Physical power-cut, raw-flash extraction, and recovery testing is still
required before a specific board can be approved.

## Current integration boundary

This is not yet an enrollment client. The DRONE currently has no Wi-Fi/BLE
commissioning flow, TLS HTTP client, enrollment state machine, or bearer
credential storage. The identity storage API must be called only by a
commissioning owner that serializes access and securely clears RAM key
material after use.

The invitation token is 32–512 UTF-8 characters at the API boundary and must
never be logged. The device must preserve the exact token bytes used to obtain
the challenge until it signs and submits the completion request.

The Overlord consumes the invitation and challenge atomically and leaves the
node pending administrator approval; a valid signature does not itself grant
trust.

## Next integration steps

- Add exact carrier-board profiles and validated partition layouts.
- Perform physical NVS-key protection, flash-extraction, power-cut, and
  recovery tests before enabling persistent identity on any board.
- Add bounded serial or BLE commissioning only after a board profile declares
  the relevant interface and a user explicitly starts provisioning.
- Add a TLS-validated HTTPS enrollment client using the exact API contracts.
- Add persistent identity rotation/recovery and device-side signed-manifest
  verification before OTA can be enabled.
