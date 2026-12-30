# DRONE persistent identity: security design

## Status

This document defines the security and lifecycle requirements for persistent
DRONE identity. It is a design gate, not an implementation claim. The current
Ed25519 keypair API remains RAM-only; production enrollment must stay disabled
until an exact carrier-board profile passes the requirements below.

## Security goals

- A DRONE retains the same cryptographic identity across ordinary reboot and
  power loss.
- Copying raw flash contents must not reveal the Ed25519 secret key.
- Firmware replacement must not silently reset or replace device identity.
- A failed write or interrupted power loss must not leave a partially accepted
  identity.
- Factory reset, decommissioning, rotation, and recovery are explicit,
  auditable state transitions.
- Generic chip-family identification alone never authorizes persistent
  identity or enrollment.

## Storage model

The Ed25519 secret key is stored only in an encrypted NVS namespace. The
public key may be stored alongside it for consistency checks. The device
identity record contains a schema version, key algorithm identifier, public
key, secret key, generation counter, lifecycle state, and integrity/version
metadata. It must not contain invitation tokens, enrollment challenges, or
bearer credentials unless a separately reviewed credential-storage design
requires them.

NVS encryption is not a standalone guarantee. Before enabling the identity
namespace, the exact board configuration must demonstrate that the NVS
encryption key material is protected against raw-flash extraction by a
supported flash-encryption/eFuse configuration, or by a separately evaluated
hardware secure element. The design must not fall back to plaintext NVS.

Secure Boot is a complementary control: it authenticates executable firmware
and helps prevent malicious firmware from reading identity material. It does
not itself encrypt NVS data. Flash encryption protects data at rest but does
not protect keys from compromised authorized firmware or an attacker with
runtime code execution. These controls must be described separately in board
security profiles.

## Board security capability gate

A board profile may enable persistent identity only when all of the following
are explicit and validated for that exact carrier board and module:

1. Exact chip target and silicon revision support the selected ESP-IDF release
   and security features.
2. Flash vendor/part, capacity, mode, and supported encryption configuration
   are known; no geometry is inferred from a generic ESP32-family profile.
3. Partition table reserves an NVS encryption key partition and a dedicated
   identity namespace/partition with reviewed capacity and recovery behavior.
4. Flash encryption is provisioned in a production-safe mode with the
   required eFuse state, key protection, and irreversible-operation review.
5. Secure Boot configuration and signed firmware update policy are defined.
6. Brownout/power-loss behavior and atomic record replacement are tested.
7. Factory provisioning, key backup prohibition, decommissioning, and
   RMA/recovery procedures are documented.
8. The security configuration is checked at boot. Missing, inconsistent, or
   unexpectedly disabled protections put the node into a non-enrolling
   degraded state.

The existing `*-generic` profiles do not satisfy this gate. Their current
chip-family identity and conservative peripheral declarations are not evidence
of flash geometry, eFuse provisioning, secure boot state, or encryption-key
availability.

## Provisioning and first boot

Provisioning is a controlled manufacturing or administrator-authorized
commissioning operation, not an automatic first-boot side effect.

1. Identify the chip and exact carrier-board profile.
2. Verify the signed firmware image and partition layout against that profile.
3. Inspect security-feature state without modifying irreversible eFuses.
4. If required protections are absent, stop and enter an explicit
   manufacturing-provisioning workflow. Never silently burn eFuses.
5. Provision flash encryption and Secure Boot only through a board-specific,
   reviewed procedure with a recovery/replacement plan.
6. Initialize encrypted NVS and verify that the encryption key partition is
   usable and protected.
7. Generate the Ed25519 keypair inside the device; persist it to encrypted NVS
   and read it back to verify public/secret key consistency.
8. Commit an identity record atomically. Only after successful verification
   may the device report that it has a persistent local identity.
9. Enrollment remains a separate invitation + challenge + administrator
   approval process over authenticated TLS.

No private key, NVS encryption key, invitation token, or enrollment bearer
credential may be logged or exported through diagnostics.

## Identity record lifecycle

Use a versioned record and two-slot/transactional update strategy so an
interrupted write cannot turn an incomplete record into an active identity.
On boot, validate the record version, lengths, algorithm, and keypair
consistency. Reject unknown future versions rather than interpreting them.

- **Absent:** no record exists; node is uncommissioned.
- **Valid:** encrypted record and keypair consistency checks pass.
- **Corrupt:** record exists but cannot be authenticated or validated; do not
  generate a replacement automatically.
- **Unsupported:** record version or algorithm is unknown; preserve data and
  require an explicit supported migration.
- **Revoked/decommissioned:** identity is locally disabled and must not enroll
  or authenticate. Server-side revocation remains authoritative.

A corrupt record must not cause silent key regeneration: that would create a
new device identity while potentially leaving the old identity trusted by the
Overlord. Recovery requires administrator-authorized decommission/re-enrollment
or a separately designed secure recovery mechanism.

## Rotation and recovery

Rotation creates a new key generation and requires an authenticated,
administrator-authorized protocol that can associate the old and new public
keys. Do not overwrite the active key before the Overlord has accepted the
rotation and the device has safely committed the new generation. Define
rollback behavior and server revocation of the old credential explicitly.

There is no private-key export or cloud backup in the baseline design. If the
hardware is lost or storage is irrecoverably corrupt, the operator
decommissions the old node identity and enrolls a replacement as a new node.
Physical factory reset must not imply that the old server-side identity is
revoked; that is a separate administrative action.

## Runtime checks and fail-closed behavior

Before loading the secret key into RAM, verify the board profile's required
security state and the identity record. If flash encryption or required
key-protection checks fail, do not load the secret key, sign enrollment
proofs, or authenticate to the Hive. Keep local non-network safety functions
available where possible and expose a non-sensitive diagnostic reason.

Wipe temporary key material after use with the libsodium secure wipe helper.
Do not claim that RAM wiping defeats invasive physical attacks, DMA, crash
dumps, or compromised firmware.

## Validation required before implementation is enabled

- Hardware tests on every exact board/profile and supported silicon revision.
- Raw-flash extraction test demonstrating encrypted identity and protected
  NVS encryption key material.
- Power-cut tests during initial write, update, and rotation.
- Corrupt, truncated, unknown-version, and mismatched-key record tests.
- Reboot/power-cycle identity continuity tests.
- Security-state mismatch tests proving fail-closed enrollment behavior.
- Manufacturing provisioning and recovery drill, including irreversible eFuse
  operations on sacrificial hardware.
- Review of ESP-IDF version-specific behavior and vendor documentation for
  every supported target.

The firmware-side fail-closed policy and build-time controls are documented in\n[identity-storage-security-gate.md](identity-storage-security-gate.md).\n\n## Implementation sequence

1. Add explicit security capability fields to exact board profiles and keep
   generic profiles ineligible.
2. Add a read-only security-state diagnostic API.
3. Implement encrypted-NVS storage behind a build-time feature gate that
   defaults off; reject unsupported profiles at runtime.
4. Add record validation, atomic updates, and host/unit tests.
5. Validate provisioning and failure behavior on physical boards.
6. Only then connect persistent identity to TLS enrollment.

Until all gates pass, the production enrollment path must remain disabled.
