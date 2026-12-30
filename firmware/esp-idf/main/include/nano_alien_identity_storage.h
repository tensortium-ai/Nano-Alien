#pragma once

#include <stdbool.h>
#include <stdint.h>

#include "esp_err.h"
#include "nano_alien_identity.h"

#ifdef __cplusplus
extern "C" {
#endif

typedef struct {
    const char *board_profile_id;
    bool board_security_profile_validated;
    bool nvs_key_protection_validated;
    bool persistent_identity_feature_enabled;
    bool flash_encryption_enabled;
    bool secure_boot_enabled;
    bool persistent_identity_storage_permitted;
} nano_alien_identity_storage_policy_t;

/** Report the fail-closed identity storage policy and observed security state. */
esp_err_t nano_alien_identity_storage_get_policy(
    nano_alien_identity_storage_policy_t *out_policy);

/** Initialize the dedicated identity NVS partition using pre-provisioned keys.
 * This function never generates or replaces NVS encryption keys. */
esp_err_t nano_alien_identity_storage_init(void);

/** Persist a first identity only. Existing records are never overwritten.
 * Caller must serialize storage operations and securely clear its RAM copy.
 * The record is committed and read back before success is returned. */
esp_err_t nano_alien_identity_storage_create(
    const nano_alien_identity_keypair_t *keypair,
    uint32_t *out_generation);

/** Load and validate the existing identity. Missing, corrupt, or unsupported
 * records are errors; this function never generates a replacement. */
esp_err_t nano_alien_identity_storage_load(
    nano_alien_identity_keypair_t *out_keypair,
    uint32_t *out_generation);

#ifdef __cplusplus
}
#endif
