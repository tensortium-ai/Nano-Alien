#include <inttypes.h>
#include <stdlib.h>

#include "esp_app_desc.h"
#include "esp_err.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "nvs_flash.h"

#include "nano_alien_platform.h"
#include "nano_alien_identity_storage.h"

static const char *TAG = "nano-alien-drone";

static void log_boot_report(void)
{
    const esp_app_desc_t *app = esp_app_get_description();
    nano_alien_platform_info_t platform = {0};
    esp_err_t err = nano_alien_platform_get_info(&platform);
    if (err != ESP_OK) {
        ESP_LOGE(TAG, "Unable to read platform identity: %s", esp_err_to_name(err));
        return;
    }

    ESP_LOGI(TAG, "Nano Alien DRONE boot");
    ESP_LOGI(TAG, "Firmware: %s (%s)", app->version, app->project_name);
    ESP_LOGI(TAG, "ESP-IDF: %s", app->idf_ver);
    ESP_LOGI(TAG, "Role/channel: %s/%s", platform.device_role, platform.firmware_channel);
    ESP_LOGI(TAG, "Chip target: %s, revision: %" PRIu32 ", cores: %" PRIu32,
             platform.chip_target, platform.chip_revision, platform.cpu_core_count);
    if (platform.flash_size_valid) {
        ESP_LOGI(TAG, "Detected flash capacity: %" PRIu32 " bytes (%" PRIu32 " KiB)",
                 platform.flash_size_bytes, platform.flash_size_bytes / 1024U);
    } else {
        ESP_LOGW(TAG, "Flash capacity detection unavailable; board-specific writes must remain gated");
    }
    if (platform.partition_inventory_valid) {
        ESP_LOGI(TAG, "Partition inventory: %" PRIu32 " entries, app=%" PRIu32
                 ", data=%" PRIu32 ", declared total=%" PRIu32 " bytes",
                 platform.partition_count, platform.app_partition_count,
                 platform.data_partition_count, platform.partition_bytes_total);
    } else {
        ESP_LOGW(TAG, "Partition inventory unavailable; partition-dependent operations remain gated");
    }
    ESP_LOGI(TAG, "Firmware ABI: %s", platform.firmware_abi);
    ESP_LOGI(TAG, "Secure boot: %s; flash encryption: %s",
             platform.secure_boot_enabled ? "enabled" : "disabled",
             platform.flash_encryption_enabled ? "enabled" : "disabled");
    nano_alien_identity_storage_policy_t identity_policy = {0};
    err = nano_alien_identity_storage_get_policy(&identity_policy);
    if (err == ESP_OK) {
        ESP_LOGI(TAG, "Board profile: %s; profile validated: %s",
                 identity_policy.board_profile_id,
                 identity_policy.board_security_profile_validated ? "yes" : "no");
        ESP_LOGI(TAG, "NVS key protection validated: %s",
                 identity_policy.nvs_key_protection_validated ? "yes" : "no");
        ESP_LOGI(TAG, "Persistent identity feature: %s; storage permitted: %s",
                 identity_policy.persistent_identity_feature_enabled ? "enabled" : "disabled",
                 identity_policy.persistent_identity_storage_permitted ? "yes" : "no");
    } else {
        ESP_LOGE(TAG, "Unable to evaluate identity storage policy: %s", esp_err_to_name(err));
    }
    ESP_LOGW(TAG, "No carrier-board profile is assigned; peripheral activation remains disabled");
}

void app_main(void)
{
    ESP_LOGI(TAG, "Starting Nano Alien DRONE runtime");

    /*
     * Fail closed if NVS is unavailable. Do not erase NVS automatically:
     * that could destroy device identity or credentials during recovery.
     */
    esp_err_t nvs_err = nvs_flash_init();
    if (nvs_err != ESP_OK) {
        ESP_LOGE(TAG, "NVS initialization failed: %s", esp_err_to_name(nvs_err));
        ESP_LOGE(TAG, "Recovery requires an explicit, operator-approved procedure");
        abort();
    }

    log_boot_report();

    /*
     * Safe foundation only: no network joins, enrollment, peripheral drivers,
     * OTA, or destructive provisioning actions occur until those subsystems
     * have explicit board policy and authenticated configuration.
     */
    for (;;) {
        ESP_LOGI(TAG, "DRONE runtime alive; awaiting authenticated provisioning");
        vTaskDelay(pdMS_TO_TICKS(30000));
    }
}
