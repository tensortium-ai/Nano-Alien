# DRONE persistent identity storage validation

## Status and safety boundary

The ESP-IDF component in firmware/esp-idf/main/identity_storage.c implements encrypted-NVS identity storage, but the feature is disabled by default and is not called by the current boot or commissioning flow. This document is a validation procedure, not evidence that any board has passed it.

Do not enable CONFIG_NANO_ALIEN_ENABLE_PERSISTENT_IDENTITY, CONFIG_NANO_ALIEN_BOARD_SECURITY_PROFILE_VALIDATED, or CONFIG_NANO_ALIEN_NVS_KEY_PROTECTION_VALIDATED on a production image until the exact carrier board and the tests below have been reviewed and passed. Never use a generic ESP32-family profile as a substitute for a qualified board.

## Required board qualification record

Record the following for the exact physical board under test:

- Manufacturer, product name, revision, module/SoC marking, and flash part identification.
- ESP-IDF version, compiler/toolchain version, firmware commit, and complete build configuration.
- Partition table and offsets/sizes for bootloader, application slots, nvs_keys, and the dedicated identity NVS partition.
- Secure Boot version and verified enabled state.
- Flash-encryption mode and verified enabled state; production release-mode configuration must be reviewed before deployment.
- Provisioning procedure, key custody, operator, date, and serial/asset identifier.
- Recovery and RMA procedure, including how a failed or replaced device is prevented from inheriting another device's identity.

Attach non-secret logs and evidence. Never place private keys, NVS encryption keys, provisioning secrets, or raw flash dumps containing them in the repository or issue tracker.

## Pre-provisioning checks

1. Review the exact-board schematic, flash datasheet, boot configuration, and partition table.
2. Confirm the nvs_keys partition is a data/NVS-keys partition and is protected by the configured flash-encryption mechanism.
3. Confirm identity is a dedicated data/NVS partition and does not overlap the default application NVS or another partition.
4. Confirm Secure Boot and flash encryption are provisioned using the approved manufacturing process, with per-device key uniqueness and protected key custody.
5. Confirm the firmware's configured partition labels exactly match the partition table.
6. Confirm all security Kconfig attestations remain disabled in the unqualified baseline build.

## Required negative tests

Run these on sacrificial boards or a controlled test fixture before any production enablement:

- Unassigned, generic, malformed, or generic-suffix board profile: storage initialization is denied.
- Board-security validation flag unset: initialization is denied.
- NVS-key-protection validation flag unset: initialization is denied.
- Persistent-identity feature flag unset: initialization is denied.
- Secure Boot not enabled: initialization is denied.
- Flash encryption not enabled: initialization is denied.
- Missing nvs_keys or identity partition: initialization fails closed.
- nvs_keys partition not marked encrypted: initialization is denied.
- Missing, invalid, or unreadable NVS security configuration: initialization fails closed.
- Corrupt, truncated, unsupported-version, wrong-algorithm, nonzero-reserved-field, or invalid-keypair identity record: load fails and returns a zeroed output keypair and generation.
- Attempt to create a second identity: operation is rejected and the original record remains unchanged.
- Power loss during provisioning/write/commit: after reboot, storage must either load a fully validated record or fail closed; it must never accept a partial record.

For each test, retain the test ID, board revision, firmware SHA, setup, expected result, observed result, and evidence reference.

## Required positive and lifecycle tests

Only after the negative tests pass:

1. Provision the approved NVS encryption key material using the documented manufacturing process; firmware must not generate or rewrite those keys.
2. Verify storage initialization succeeds only on the qualified and correctly provisioned board.
3. Create an identity from a valid Ed25519 keypair and confirm generation 1 is returned.
4. Reboot and load the identity; compare the recovered public and secret keypair against the provisioned test fixture using a secure test harness.
5. Attempt a second create with a different valid keypair; verify it is rejected and the first identity remains unchanged.
6. Corrupt a copy of the record in a controlled fixture and verify validation rejects it.
7. Verify encrypted identity data is not recoverable as plaintext from an authorized raw-flash test image. Handle raw flash captures as secrets and destroy them under the test data policy.
8. Verify device replacement, factory reset, RMA, and recovery procedures do not clone or disclose device identity.

## Release gate

The Kconfig validation flags are operator attestations, not automatic proof. Enabling them requires an approved, signed qualification record for the exact board revision and firmware configuration. The release owner must review the evidence and verify the test fixture, partition table, provisioning workflow, and recovery procedure.

A board is not qualified merely because the firmware compiles or reports Secure Boot/flash-encryption status. A failed, skipped, or inconclusive required test blocks persistent identity enablement.

## Completion record

| Field | Value |
| --- | --- |
| Board manufacturer / product / revision | Pending |
| SoC and flash part | Pending |
| Firmware commit | Pending |
| ESP-IDF / toolchain | Pending |
| Partition-table revision | Pending |
| Secure Boot evidence | Pending |
| Flash-encryption evidence | Pending |
| Negative test report | Pending |
| Positive/lifecycle test report | Pending |
| Provisioning and recovery review | Pending |
| Reviewer / approval date | Pending |
| Qualification decision | **Not qualified** |
