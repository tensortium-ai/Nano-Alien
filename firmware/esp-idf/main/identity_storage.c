#include "nano_alien_identity_storage.h"

#include <string.h>

#include "esp_flash_encrypt.h"
#include "esp_secure_boot.h"
#include "sdkconfig.h"

#ifdef CONFIG_NANO_ALIEN_BOARD_SECURITY_PROFILE_VALIDATED
#define BOARD_SECURITY_PROFILE_VALIDATED true
#else
#define BOARD_SECURITY_PROFILE_VALIDATED false
#endif

#ifdef CONFIG_NANO_ALIEN_NVS_KEY_PROTECTION_VALIDATED
#define NVS_KEY_PROTECTION_VALIDATED true
#else
#define NVS_KEY_PROTECTION_VALIDATED false
#endif

#ifdef CONFIG_NANO_ALIEN_ENABLE_PERSISTENT_IDENTITY
#define PERSISTENT_IDENTITY_FEATURE_ENABLED true
#else
#define PERSISTENT_IDENTITY_FEATURE_ENABLED false
#endif

esp_err_t nano_alien_identity_storage_get_policy(
    nano_alien_identity_storage_policy_t *out_policy)
{
    if (out_policy == NULL) {
        return ESP_ERR_INVALID_ARG;
    }

    memset(out_policy, 0, sizeof(*out_policy));
    out_policy->board_profile_id = CONFIG_NANO_ALIEN_BOARD_PROFILE_ID;
    out_policy->board_security_profile_validated =
        BOARD_SECURITY_PROFILE_VALIDATED;
    out_policy->nvs_key_protection_validated = NVS_KEY_PROTECTION_VALIDATED;
    out_policy->persistent_identity_feature_enabled =
        PERSISTENT_IDENTITY_FEATURE_ENABLED;
    out_policy->flash_encryption_enabled = esp_flash_encryption_enabled();
    out_policy->secure_boot_enabled = esp_secure_boot_enabled();

    const bool profile_is_assigned =
        CONFIG_NANO_ALIEN_BOARD_PROFILE_ID[0] != '\0' &&
        strcmp(CONFIG_NANO_ALIEN_BOARD_PROFILE_ID, "unassigned") != 0;

    out_policy->persistent_identity_storage_permitted =
        profile_is_assigned &&
        out_policy->board_security_profile_validated &&
        out_policy->nvs_key_protection_validated &&
        out_policy->persistent_identity_feature_enabled &&
        out_policy->flash_encryption_enabled &&
        out_policy->secure_boot_enabled;

    return ESP_OK;
}
