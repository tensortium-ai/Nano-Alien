# Overlord board security capability contract

The hardware profile registry exposes security posture alongside chip target,
radio and peripheral capabilities. The five current profiles are generic
silicon-family profiles, not exact carrier-board definitions.

For every generic profile:

- `board_security_profile_validated` is false.
- `nvs_key_protection_validated` is false.
- `secure_boot_required` and `flash_encryption_required` are true
  prerequisites for future persistent identity storage.
- `persistent_identity_storage_allowed` is false.

These fields are descriptive policy metadata, not a remote assertion that a
device has Secure Boot, flash encryption, or protected NVS keys enabled. A
generic profile cannot be promoted to a validated profile by device-reported
claims. Exact carrier-board profiles require reviewed hardware configuration
and physical validation evidence before their security metadata can change.

The fields are included in `GET /v1/hardware/boards` through the existing
profile serialization. They do not change enrollment, approval, firmware
signing, or device authorization behavior.
