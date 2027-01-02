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
    uint32_t partition_count;
    uint32_t app_partition_count;
    uint32_t data_partition_count;
    uint32_t partition_bytes_total;
    bool flash_size_valid;
    bool partition_inventory_valid;
    bool flash_encryption_enabled;
    bool secure_boot_enabled;
} nano_alien_platform_info_t;

/**
 * Populate conservative silicon/runtime identity and read-only flash metadata.
 *
 * This reports the ESP chip family, detected flash capacity, and aggregate
 * partition-table metadata only. It does not infer a carrier-board identity,
 * pin map, or attached modules. Failed reads are represented by validity flags.
 */
esp_err_t nano_alien_platform_get_info(nano_alien_platform_info_t *out_info);
