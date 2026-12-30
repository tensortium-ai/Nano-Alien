# DRONE identity-storage security gate

## Purpose

The firmware now exposes a fail-closed policy check for future persistent
identity storage. It is a diagnostic and policy boundary only: it does not
initialize an encrypted NVS partition, read or write a private key, configure
Secure Boot, enable flash encryption, burn eFuses, or enable enrollment.

## Build-time controls

- `CONFIG_NANO_ALIEN_BOARD_PROFILE_ID` identifies the exact carrier-board
  profile. It defaults to `unassigned`.
- `CONFIG_NANO_ALIEN_BOARD_SECURITY_PROFILE_VALIDATED` is an explicit
  operator/build attestation and defaults to `n`.
- `CONFIG_NANO_ALIEN_NVS_KEY_PROTECTION_VALIDATED` defaults to `n` and
  requires the board validation option. It attests that the NVS encryption
  key partition and its protection passed raw-flash extraction and recovery
  tests.
- `CONFIG_NANO_ALIEN_ENABLE_PERSISTENT_IDENTITY` defaults to `n` and depends
  on both validation options.

These settings are not proof of hardware security. A profile may be marked
validated only after the exact board and silicon revision have passed the
hardware and provisioning checks in
[persistent-identity-security-design.md](persistent-identity-security-design.md).
Do not set the validation option for a generic chip-family profile.

## Runtime policy

`nano_alien_identity_storage_get_policy()` reports the configured profile,
build-time controls, and observed Secure Boot/flash-encryption state.
Persistent identity storage is permitted only when all of these conditions
hold:

1. The profile identifier is assigned and is not `unassigned`.
2. The exact-board security profile is marked validated.
3. NVS encryption-key protection has separately passed hardware validation.
4. The persistent-identity feature is enabled at build time.
5. Runtime flash encryption is enabled.
6. Runtime Secure Boot is enabled.

Any missing condition leaves the policy false. This API does not establish
that NVS encryption keys are provisioned or protected; that must be validated
by the later storage implementation and physical-board tests.

## Current status

All generic profiles remain ineligible. The feature defaults off for every
target. The current boot path remains unchanged with respect to NVS: it uses
the existing non-destructive initialization behavior and does not store an
identity. Production enrollment remains disabled.
