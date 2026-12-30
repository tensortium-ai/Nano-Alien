# DRONE device identity and enrollment cryptography

The Overlord enrollment protocol uses Ed25519 proof-of-possession. The DRONE
implementation uses the Espressif Component Registry's
`espressif/libsodium` component rather than relying on mbedTLS Ed25519 support
or implementing cryptography locally.

## Canonical enrollment proof

The device signs exactly these bytes:

1. ASCII `NANO-ALIEN-DEVICE-ENROLLMENT-V1` followed by one NUL byte.
2. The 32 raw bytes decoded from the Overlord's URL-safe Base64 challenge.
3. SHA-256 of the invitation token's UTF-8 bytes.

The detached Ed25519 signature is 64 bytes. The public key is 32 bytes. The
wire API encodes these byte strings as unpadded URL-safe Base64. This matches
`services/overlord-api/app/security/proof_of_possession.py`.

## Current implementation boundary

`nano_alien_identity_generate` creates a keypair in caller-owned RAM;
`nano_alien_identity_sign_enrollment` signs the canonical proof; and
`nano_alien_identity_clear` securely wipes the caller-owned keypair.

**This is not yet a persistent device identity or an enrollment client.**
The keypair is intentionally not written to NVS. Storing a private key in
unencrypted flash would silently weaken device identity. Persistent identity
must be added together with a supported encrypted-storage and recovery
configuration for each board profile. Until then, a generated keypair is
ephemeral and must not be used to enroll a production node.

The invitation token and private key must never be logged. The Overlord still
consumes the invitation and challenge atomically and leaves the node pending
administrator approval; a valid signature does not itself grant trust.

## Next integration steps

- Select and validate encrypted NVS/key-protection configuration for actual
  carrier boards and their flash/partition layouts.
- Add bounded serial or BLE commissioning only after a board profile declares
  the relevant interface and a user explicitly starts provisioning.
- Add a TLS-validated HTTPS enrollment client using the exact API contracts.
- Add persistent identity rotation/recovery and device-side signed-manifest
  verification before OTA can be enabled.
