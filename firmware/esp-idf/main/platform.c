#include "nano_alien_platform.h"

#include <string.h>

#include "esp_flash.h"
#include "esp_flash_encrypt.h"
#include "esp_secure_boot.h"
#include "esp_system.h"
#include "sdkconfig.h"

static const char *configured_chip_target(void)
{
#if CONFIG_IDF_TARGET_ESP32
    return "esp32";
#elif CONFIG_IDF_TARGET_ESP32S2
    return "esp32s2";
#elif CONFIG_IDF_TARGET_ESP32S3
    return "esp32s3";
#elif CONFIG_IDF_TARGET_ESP32C3
    return "esp32c3";
#elif CONFIG_IDF_TARGET_ESP32C6
    return "esp32c6";
#else
    return "unsupported";
#endif
}

esp_err_t nano_alien_platform_get_info(nano_alien_platform_info_t *out_info)
{
    if (out_info == NULL) {
        return ESP_ERR_INVALID_ARG;
    }

    esp_chip_info_t chip_info = {0};
    esp_chip_info(&chip_info);

    memset(out_info, 0, sizeof(*out_info));
    out_info->chip_target = configured_chip_target();
    out_info->firmware_abi = "nano-alien-drone-v1";
    out_info->device_role = CONFIG_NANO_ALIEN_DEVICE_ROLE;
    out_info->firmware_channel = CONFIG_NANO_ALIEN_FIRMWARE_CHANNEL;
    out_info->chip_revision = (uint32_t)chip_info.revision;
    out_info->cpu_core_count = (uint32_t)chip_info.cores;
    out_info->feature_flags = (uint32_t)chip_info.features;
    out_info->flash_encryption_enabled = esp_flash_encryption_enabled();
    out_info->secure_boot_enabled = esp_secure_boot_enabled();

    /*
     * esp_flash_get_size reads the configured flash chip metadata; it does
     * not erase, write, or alter eFuses. Keep failure explicit rather than
     * guessing from the board name or silicon family.
     */
    uint32_t flash_size = 0;
    const esp_err_t flash_err = esp_flash_get_size(esp_flash_default_chip, &flash_size);
    if (flash_err == ESP_OK && flash_size > 0) {
        out_info->flash_size_bytes = flash_size;
        out_info->flash_size_valid = true;
    }

    return ESP_OK;
}
