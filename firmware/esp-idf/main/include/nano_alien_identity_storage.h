#pragma once

#include <stdbool.h>

#include "esp_err.h"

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

/**
 * Report whether persistent identity storage is permitted by both the
 * build-time board policy and the observed runtime security state.
 *
 * This is a policy/diagnostic gate only. It does not initialize NVS, access
 * key material, provision eFuses, or enable network enrollment.
 */
esp_err_t nano_alien_identity_storage_get_policy(
    nano_alien_identity_storage_policy_t *out_policy);

#ifdef __cplusplus
}
#endif
