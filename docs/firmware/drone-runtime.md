# DRONE firmware runtime

The first firmware project lives in `firmware/esp-idf/` and uses ESP-IDF 5.4.2 with the FreeRTOS runtime supplied by ESP-IDF. CI compiles the project for ESP32, ESP32-S2, ESP32-S3, ESP32-C3, and ESP32-C6.

## Current boot behavior

1. ESP-IDF starts the application and reports its build metadata.
2. NVS initialization is attempted. If it fails, the firmware fails closed; it does not erase NVS automatically because doing so could destroy identity or credentials.
3. The runtime reports the configured silicon target, chip revision/core count, firmware ABI, role/channel, read-only detected flash capacity (when available), aggregate partition inventory (when available), and Secure Boot/flash-encryption state.
4. The partition inventory counts app/data entries and reports their declared aggregate size. It does not read partition contents, alter flash, or prove that a firmware release's partition layout is compatible. A missing inventory is reported explicitly; partition-dependent operations remain gated.
5. The device remains in a safe idle supervisor loop.

This foundation deliberately does not join Wi-Fi, advertise BLE, enroll, activate peripheral drivers, or initiate OTA. Those actions need authenticated configuration, exact carrier-board profiles, credential lifecycle, and safety policy first.

## Build locally

Install ESP-IDF 5.4.2 using Espressif's official installation procedure, activate its environment, then run:

```bash
cd firmware/esp-idf
idf.py set-target esp32
idf.py build
```

Repeat with `esp32s2`, `esp32s3`, `esp32c3`, or `esp32c6` as appropriate. Build output is target-specific and must not be committed.

## Security boundary

The generic chip target is not an exact board identity. Do not infer flash geometry, partition offsets, pin assignments, power limits, radio availability, or attached modules from it. Do not enable production Secure Boot or flash encryption by default: those are irreversible or operationally sensitive provisioning decisions that require a documented key custody and recovery plan.

The firmware does not yet verify the Overlord's Ed25519 firmware manifest or install updates. Device-side signature verification and rollback-safe OTA are required before autonomous updates can be enabled.
