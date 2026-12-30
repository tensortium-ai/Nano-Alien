# DRONE encrypted identity storage

## Status and safety gate

The firmware now contains an encrypted-NVS identity record implementation,
but it is **disabled by default** and remains unavailable to all generic
ESP32-family profiles. No generic profile is eligible for persistent identity.

Storage is permitted only when the existing policy gate confirms an assigned
exact-board profile, board-security validation, separate NVS-key-protection
validation, the build feature flag, runtime flash encryption, and runtime
Secure Boot. These Kconfig values are operator attestations, not proof by
themselves; they must only be enabled after the physical validation plan in
[persistent-identity-security-design.md](persistent-identity-security-design.md)
has passed.

## Partition requirements

A board-specific partition table must provide:

- A `data,nvs_keys` partition with the configured key-partition label.
- A separate `data,nvs` partition with the configured identity-partition label.
- Flash-encryption and Secure-Boot configuration validated for the exact
  carrier board and silicon revision.

The firmware requires the key partition to carry ESP-IDF's flash-encryption
partition flag, reads the existing NVS security configuration from that key
partition, and initializes the identity partition with
`nvs_flash_secure_init_partition()`. It never generates, replaces, exports,
or logs NVS encryption keys. Missing partitions, missing keys, and disabled
security policy stop the operation. Do not reuse the default application NVS
partition for the identity namespace.

The implementation follows the ESP-IDF 5.4 NVS encryption flow:
[Espressif NVS encryption guide](https://docs.espressif.com/projects/esp-idf/en/release-v5.4/esp32/api-reference/storage/nvs_encryption.html).

## Identity record behavior

- The record is versioned and stores Ed25519 algorithm metadata, a generation,
  and the public/secret keypair.
- Creation is first-write-only. If an identity record already exists, create
  returns an error rather than replacing it.
- A successful create is committed and read back; the record's metadata and
  public/secret key consistency are validated before success.
- Load validates record size, version, algorithm, generation, and keypair
  consistency before releasing the keypair to the caller.
- Missing, corrupt, or unsupported records never trigger automatic key
  regeneration. The caller must wipe RAM key material after use.
- This initial slice does not implement key rotation, factory reset, backup,
  recovery, invitation storage, bearer-credential storage, or enrollment.

All storage calls must be serialized by the commissioning owner. Physical
power-cut, raw-flash extraction, and recovery tests remain required before
enabling the feature on any board.
