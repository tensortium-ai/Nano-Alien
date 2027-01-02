#pragma once

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "esp_chip_info.h"
#include "esp_err.h"

typedef struct {
    const char *chip_target;
    const char *firmware_abi;
    const char *device_role;
    const char *firmware_channel;
    uint32_t chip_revision;
    uint32_t cpu_core_count;
    uint32_t feature_flags;
    uint32_t flash_size_bytes;
    bool flash_size_valid;
    bool flash_encryption_enabled;
    bool secure_boot_enabled;
} nano_alien_platform_info_t;

/**
 * Populate conservative silicon/runtime identity and read-only flash capacity.
 *
 * This reports the ESP chip family and detected flash capacity only. It does
 * not infer a carrier-board identity, partition layout, pin map, or attached
 * modules. A failed flash-size read is represented by flash_size_valid=false.
 */
esp_err_t nano_alien_platform_get_info(nano_alien_platform_info_t *out_info);
