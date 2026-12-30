#include "nano_alien_identity_storage.h"

#include <string.h>

#include "esp_flash_encrypt.h"
#include "esp_partition.h"
#include "esp_secure_boot.h"
#include "nvs.h"
#include "nvs_flash.h"
#include "sdkconfig.h"
#include <sodium.h>

#ifndef CONFIG_NANO_ALIEN_NVS_KEY_PARTITION
#define CONFIG_NANO_ALIEN_NVS_KEY_PARTITION "nvs_keys"
#endif
#ifndef CONFIG_NANO_ALIEN_IDENTITY_NVS_PARTITION
#define CONFIG_NANO_ALIEN_IDENTITY_NVS_PARTITION "identity"
#endif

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

#define IDENTITY_NAMESPACE "drone_id"
#define IDENTITY_RECORD_KEY "identity_v1"
#define IDENTITY_RECORD_MAGIC UINT32_C(0x4E414944)
#define IDENTITY_RECORD_VERSION UINT16_C(1)
#define IDENTITY_ALGORITHM_ED25519 UINT8_C(1)

typedef struct {
    uint32_t magic;
    uint16_t version;
    uint8_t algorithm;
    uint8_t reserved;
    uint32_t generation;
    nano_alien_identity_keypair_t keypair;
} identity_record_t;

static bool s_identity_partition_initialized;

static bool profile_is_assigned(void)
{
    const char *profile = CONFIG_NANO_ALIEN_BOARD_PROFILE_ID;
    if (profile[0] == '\0' || strcmp(profile, "unassigned") == 0 ||
        strcmp(profile, "generic") == 0) {
        return false;
    }
    const size_t length = strlen(profile);
    for (size_t i = 0; i < length; ++i) {
        const char c = profile[i];
        const bool allowed = (c >= 'a' && c <= 'z') ||
                             (c >= '0' && c <= '9') ||
                             c == '-' || c == '_' || c == '.';
        if (!allowed) return false;
    }
    /* Generic silicon-family profiles must never be promoted by Kconfig. */
    return length < 8 || strcmp(profile + length - 8, "-generic") != 0;
}

static esp_err_t validate_keypair(const nano_alien_identity_keypair_t *keypair)
{
    if (keypair == NULL || sodium_init() < 0) {
        return ESP_ERR_INVALID_ARG;
    }
    uint8_t seed[crypto_sign_SEEDBYTES] = {0};
    uint8_t derived_public[NANO_ALIEN_ED25519_PUBLIC_KEY_BYTES] = {0};
    uint8_t derived_secret[NANO_ALIEN_ED25519_SECRET_KEY_BYTES] = {0};
    const int seed_result = crypto_sign_ed25519_sk_to_seed(seed, keypair->secret_key);
    const int key_result = seed_result == 0
        ? crypto_sign_seed_keypair(derived_public, derived_secret, seed)
        : -1;
    const bool matches = key_result == 0 &&
        sodium_memcmp(derived_public, keypair->public_key, sizeof(derived_public)) == 0 &&
        sodium_memcmp(derived_secret, keypair->secret_key, sizeof(derived_secret)) == 0;
    sodium_memzero(seed, sizeof(seed));
    sodium_memzero(derived_public, sizeof(derived_public));
    sodium_memzero(derived_secret, sizeof(derived_secret));
    return matches ? ESP_OK : ESP_ERR_INVALID_ARG;
}

static esp_err_t validate_record(const identity_record_t *record)
{
    if (record == NULL || record->magic != IDENTITY_RECORD_MAGIC ||
        record->version != IDENTITY_RECORD_VERSION ||
        record->algorithm != IDENTITY_ALGORITHM_ED25519 ||
        record->reserved != 0 || record->generation == 0) {
        return ESP_ERR_INVALID_STATE;
    }
    return validate_keypair(&record->keypair);
}

esp_err_t nano_alien_identity_storage_get_policy(
    nano_alien_identity_storage_policy_t *out_policy)
{
    if (out_policy == NULL) return ESP_ERR_INVALID_ARG;
    memset(out_policy, 0, sizeof(*out_policy));
    out_policy->board_profile_id = CONFIG_NANO_ALIEN_BOARD_PROFILE_ID;
    out_policy->board_security_profile_validated = BOARD_SECURITY_PROFILE_VALIDATED;
    out_policy->nvs_key_protection_validated = NVS_KEY_PROTECTION_VALIDATED;
    out_policy->persistent_identity_feature_enabled = PERSISTENT_IDENTITY_FEATURE_ENABLED;
    out_policy->flash_encryption_enabled = esp_flash_encryption_enabled();
    out_policy->secure_boot_enabled = esp_secure_boot_enabled();
    out_policy->persistent_identity_storage_permitted =
        profile_is_assigned() &&
        out_policy->board_security_profile_validated &&
        out_policy->nvs_key_protection_validated &&
        out_policy->persistent_identity_feature_enabled &&
        out_policy->flash_encryption_enabled &&
        out_policy->secure_boot_enabled;
    return ESP_OK;
}

esp_err_t nano_alien_identity_storage_init(void)
{
    if (s_identity_partition_initialized) return ESP_OK;

    nano_alien_identity_storage_policy_t policy = {0};
    esp_err_t err = nano_alien_identity_storage_get_policy(&policy);
    if (err != ESP_OK) return err;
    if (!policy.persistent_identity_storage_permitted) return ESP_ERR_NOT_ALLOWED;

    const esp_partition_t *keys_partition = esp_partition_find_first(
        ESP_PARTITION_TYPE_DATA, ESP_PARTITION_SUBTYPE_DATA_NVS_KEYS,
        CONFIG_NANO_ALIEN_NVS_KEY_PARTITION);
    const esp_partition_t *identity_partition = esp_partition_find_first(
        ESP_PARTITION_TYPE_DATA, ESP_PARTITION_SUBTYPE_DATA_NVS,
        CONFIG_NANO_ALIEN_IDENTITY_NVS_PARTITION);
    if (keys_partition == NULL || identity_partition == NULL) return ESP_ERR_NOT_FOUND;
    /* NVS encryption keys themselves must be protected by flash encryption. */
    if (!keys_partition->encrypted) return ESP_ERR_NOT_ALLOWED;

    nvs_sec_cfg_t security_config = {0};
    err = nvs_flash_read_security_cfg(keys_partition, &security_config);
    if (err == ESP_OK) {
        err = nvs_flash_secure_init_partition(
            CONFIG_NANO_ALIEN_IDENTITY_NVS_PARTITION, &security_config);
    }
    sodium_memzero(&security_config, sizeof(security_config));
    if (err == ESP_OK) s_identity_partition_initialized = true;
    return err;
}

esp_err_t nano_alien_identity_storage_create(
    const nano_alien_identity_keypair_t *keypair, uint32_t *out_generation)
{
    if (keypair == NULL || out_generation == NULL) return ESP_ERR_INVALID_ARG;
    *out_generation = 0;
    esp_err_t err = validate_keypair(keypair);
    if (err != ESP_OK) return err;
    err = nano_alien_identity_storage_init();
    if (err != ESP_OK) return err;

    nvs_handle_t handle = 0;
    err = nvs_open_from_partition(CONFIG_NANO_ALIEN_IDENTITY_NVS_PARTITION,
                                  IDENTITY_NAMESPACE, NVS_READWRITE, &handle);
    if (err != ESP_OK) return err;

    size_t existing_size = 0;
    err = nvs_get_blob(handle, IDENTITY_RECORD_KEY, NULL, &existing_size);
    if (err == ESP_OK) {
        nvs_close(handle);
        return ESP_ERR_INVALID_STATE; /* First-write-only: never replace identity. */
    }
    if (err != ESP_ERR_NVS_NOT_FOUND) {
        nvs_close(handle);
        return err;
    }

    identity_record_t record = {0};
    record.magic = IDENTITY_RECORD_MAGIC;
    record.version = IDENTITY_RECORD_VERSION;
    record.algorithm = IDENTITY_ALGORITHM_ED25519;
    record.generation = 1;
    memcpy(&record.keypair, keypair, sizeof(record.keypair));

    err = nvs_set_blob(handle, IDENTITY_RECORD_KEY, &record, sizeof(record));
    if (err == ESP_OK) err = nvs_commit(handle);

    identity_record_t verified = {0};
    size_t verified_size = sizeof(verified);
    if (err == ESP_OK) {
        err = nvs_get_blob(handle, IDENTITY_RECORD_KEY, &verified, &verified_size);
    }
    if (err == ESP_OK && verified_size != sizeof(verified)) err = ESP_ERR_INVALID_SIZE;
    if (err == ESP_OK) err = validate_record(&verified);
    if (err == ESP_OK &&
        sodium_memcmp(&verified.keypair, keypair, sizeof(*keypair)) != 0) {
        err = ESP_ERR_INVALID_STATE;
    }
    if (err == ESP_OK) *out_generation = verified.generation;

    sodium_memzero(&record, sizeof(record));
    sodium_memzero(&verified, sizeof(verified));
    nvs_close(handle);
    return err;
}

esp_err_t nano_alien_identity_storage_load(
    nano_alien_identity_keypair_t *out_keypair, uint32_t *out_generation)
{
    if (out_keypair == NULL || out_generation == NULL) return ESP_ERR_INVALID_ARG;
    memset(out_keypair, 0, sizeof(*out_keypair));
    *out_generation = 0;
    esp_err_t err = nano_alien_identity_storage_init();
    if (err != ESP_OK) return err;

    nvs_handle_t handle = 0;
    err = nvs_open_from_partition(CONFIG_NANO_ALIEN_IDENTITY_NVS_PARTITION,
                                  IDENTITY_NAMESPACE, NVS_READONLY, &handle);
    if (err != ESP_OK) return err;

    identity_record_t record = {0};
    size_t record_size = sizeof(record);
    err = nvs_get_blob(handle, IDENTITY_RECORD_KEY, &record, &record_size);
    if (err == ESP_OK && record_size != sizeof(record)) err = ESP_ERR_INVALID_SIZE;
    if (err == ESP_OK) err = validate_record(&record);
    if (err == ESP_OK) {
        memcpy(out_keypair, &record.keypair, sizeof(*out_keypair));
        *out_generation = record.generation;
    } else {
        sodium_memzero(out_keypair, sizeof(*out_keypair));
        *out_generation = 0;
    }
    sodium_memzero(&record, sizeof(record));
    nvs_close(handle);
    return err;
}
