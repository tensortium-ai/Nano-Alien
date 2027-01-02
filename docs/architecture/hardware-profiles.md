# Hardware profile registry

The Overlord exposes `GET /v1/hardware/boards` and accepts only registered profile IDs during device enrollment. The initial registry describes generic ESP32, ESP32-S2, ESP32-S3, ESP32-C3, and ESP32-C6 silicon-family capabilities.

These are family-level compatibility profiles, not claims that every development board in a family shares the same flash size, partition map, pinout, power budget, USB wiring, or attached peripherals. The registry therefore requires flash detection and verification during provisioning, a partition layout matching the signed firmware manifest, and an exact board-level profile before peripheral use. Unknown profile IDs are rejected before enrollment persistence.

Radio and interface declarations are intentionally conservative and family-specific. In particular, ESP32-S2 does not advertise Bluetooth, the original ESP32 distinguishes Bluetooth Classic and BLE, and ESP32-C6 advertises IEEE 802.15.4. USB and peripheral availability still depends on the exact board design and firmware configuration.

Initial physical hardware inventory and qualification gates are recorded in [initial hardware inventory](initial-hardware-inventory.md). The ESP32-WROOM-32E module and ESP32-C3 SuperMini are development candidates only; neither has an approved exact-board profile yet. The WROOM-32E requires a carrier/programming fixture, and SuperMini board variants must be identified before assigning fixed hardware properties.

Future exact-board entries should be reviewed and added with stable IDs and validated datasheet-derived constraints. Never infer a pin assignment, flash capacity, or power limit from the silicon family alone.
