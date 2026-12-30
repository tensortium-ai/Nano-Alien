# DRONE device identity and enrollment cryptography

The Overlord enrollment protocol uses Ed25519 proof-of-possession. The DRONE
implementation uses the Espressif Component Registry's
`espressif/libsodium` component rather than relying on mbedTLS Ed25519 support
or implementing cryptography locally.

## Enrollment wire contract

The Overlord exposes two public enrollment endpoints:

1. `POST /v1/nodes/enrollment/challenge` accepts
   `invitation_token` and `public_key`. The public key is 32 raw bytes
   encoded as unpadded URL-safe Base64 (43 characters).
2. `POST /v1/nodes/enrollment/complete` accepts `invitation_token`,
   `challenge`, `signature`, `hardware_profile_id`, `transport`, and
   optional `firmware_version`. The challenge is 32 bytes encoded as
   unpadded URL-safe Base64 (43 characters); the detached signature is 64
   bytes encoded the same way (86 characters).

The device signs exactly these bytes:

1. ASCII `NANO-ALIEN-DEVICE-ENROLLMENT-V1` followed by one NUL byte.
2. The 32 raw bytes decoded from the Overlord's URL-safe Base64 challenge.
3. SHA-256 of the invitation token's UTF-8 bytes.

This matches
`services/overlord-api/app/security/proof_of_possession.py` and
`services/overlord-api/app/schemas/device_enrollment.py`.

The DRONE identity module provides `nano_alien_identity_decode_challenge`,
`nano_alien_identity_encode_public_key`, and
`nano_alien_identity_encode_signature`. Challenge decoding rejects padded,
malformed, non-canonical, and wrong-length encodings. Encoders emit the
canonical unpadded URL-safe representation expected by Overlord.

## Cryptographic primitives

`nano_alien_identity_generate` creates an Ed25519 keypair in caller-owned RAM;
`nano_alien_identity_sign_enrollment` signs the canonical proof; and
`nano_alien_identity_clear` securely wipes the caller-owned keypair.

The invitation token is 32–512 UTF-8 characters at the API boundary and must
never be logged. The device must preserve the exact token bytes used to obtain
the challenge until it signs and submits the completion request.

## Current implementation boundary

**This is not yet a persistent device identity or an enrollment client.**
The keypair is intentionally not written to NVS. Storing a private key in
unencrypted flash would silently weaken device identity. Persistent identity
must be added together with a supported encrypted-storage and recovery
configuration for each exact carrier-board profile. Until then, a generated
keypair is ephemeral and must not be used to enroll a production node.

The Overlord consumes the invitation and challenge atomically and leaves the
node pending administrator approval; a valid signature does not itself grant
trust. The DRONE currently has no network provisioning, TLS client, enrollment
state machine, or persistent identity.

## Persistent identity design gate

The security requirements and lifecycle design for persistent key storage are
specified in [DRONE persistent identity: security design](persistent-identity-security-design.md).
The design explicitly keeps generic chip-family profiles ineligible until an
exact carrier-board security configuration has been validated. It is not an
implementation claim; production enrollment remains disabled until the gates
are met.

## Next integration steps

- Select and validate encrypted NVS/key-protection configuration for actual
  carrier boards and their flash/partition layouts.
- Add bounded serial or BLE commissioning only after a board profile declares
  the relevant interface and a user explicitly starts provisioning.
- Add a TLS-validated HTTPS enrollment client using the exact API contracts.
- Add persistent identity rotation/recovery and device-side signed-manifest
  verification before OTA can be enabled.
