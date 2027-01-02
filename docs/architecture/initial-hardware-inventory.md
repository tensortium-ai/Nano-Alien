# Initial hardware inventory and qualification plan

## Confirmed hardware on hand

The initial development inventory reported for Nano Alien is:

| Item | Confirmed description | Firmware target | Qualification status |
|---|---|---|---|
| ESP32-WROOM-32E | WROOM-32E module; no DevKit/carrier board reported | `esp32` | Module identified; carrier, power, USB/UART, flash and partition details pending |
| ESP32-C3 SuperMini | ESP32-C3 SuperMini development board | `esp32c3` | Candidate board identified; exact vendor/revision and component variants pending |

These are development targets, not qualified production boards. The WROOM-32E is a module, not a complete USB development board. It needs a suitable carrier or custom fixture with the required power, boot-strapping, reset and serial/programming connections before bench flashing. Do not assume a USB connector or USB-to-UART bridge exists on the module itself.

“ESP32-C3 SuperMini” is a small family of five main variants, rather than a single guaranteed PCB implementation. Development must not wait for an individual board photograph: proceed against the common ESP32-C3 silicon baseline and the five-variant compatibility matrix, while keeping board-specific properties conservative until validated. The variants may differ in USB connector/interface, flash component, regulator, LEDs and pin labeling. Detect the chip and available flash non-destructively at connection time; never infer pinout, power limits, peripheral wiring or security capability from the SuperMini name alone. Add exact per-variant profiles as evidence becomes available, without blocking generic C3 firmware builds, API work, or the development flasher.

## Safe initial development scope

1. Keep both targets on the existing generic ESP32-family firmware builds until physical identification is complete.
2. Use the C3 SuperMini as the first practical USB-flasher candidate only after confirming its exact board revision, USB data path and bootloader entry procedure.
3. Treat the WROOM-32E as a module-level target until a carrier/fixture is selected and documented. A chip-family match is not sufficient to claim board compatibility.
4. Read and record detected flash manufacturer/size and inspect the partition table before any erase or write operation.
5. Use only CI development HEX images for initial bench testing. They are unsigned development artifacts, not production releases.
6. Do not enable persistent identity, NVS key protection, Secure Boot or flash-encryption provisioning based solely on these names. Security qualification requires exact board evidence and a controlled provisioning/recovery plan.
7. Never burn security eFuses or perform destructive flash operations as part of automatic detection.

## Required identification record

Complete one record per physical board/module before creating an exact board profile:

- Manufacturer/vendor and product URL or purchase description, if known.
- Board/module marking, revision and clear photographs of both sides.
- SoC/module marking and external flash part marking, if readable.
- USB connector and USB interface/bridge identification (C3 board).
- Regulator marking and supported input-voltage range.
- Antenna type and keep-out constraints.
- Pin labels and verified boot/reset/programming controls.
- Measured or datasheet-confirmed flash capacity.
- ESP-IDF target, firmware commit and build configuration.
- Partition-table revision and flash offsets/sizes.
- Serial log evidence for boot, reset and download-mode entry.
- Recovery procedure and any board-specific caveats.

Do not publish private serial numbers or other unique identifiers in public documentation.

## Qualification gates

### ESP32-C3 SuperMini

- [ ] Exact vendor and board revision recorded.
- [ ] USB data connection and USB-JTAG/serial or USB-UART implementation identified.
- [ ] Bootloader entry and recovery procedure verified.
- [ ] Flash part and capacity confirmed.
- [ ] Power input and regulator limits confirmed.
- [ ] Pinout and board peripherals checked against the actual PCB.
- [ ] Non-destructive connect/detect test passed.
- [ ] Development-image flash and reboot tested on sacrificial hardware.
- [ ] Interrupted-write/recovery behavior tested.
- [ ] Partition/security configuration reviewed before identity work.

### ESP32-WROOM-32E module

- [ ] Carrier board or controlled programming fixture selected.
- [ ] Carrier schematic/revision and module pin mapping reviewed.
- [ ] 3.3 V supply capability, reset and boot-strapping verified.
- [ ] UART/programming adapter voltage and wiring verified.
- [ ] Flash part/capacity and module revision confirmed.
- [ ] Antenna keep-out and RF layout requirements respected.
- [ ] Non-destructive connect/detect test passed.
- [ ] Development-image flash and reboot tested on sacrificial hardware.
- [ ] Partition/security configuration reviewed before identity work.

## Current decision

Both items are accepted as development hardware candidates. Neither is qualified for production identity storage, secure provisioning, OTA release, or production flashing. The C3 SuperMini is the first candidate for a practical USB-flasher bench test. The WROOM-32E remains blocked on selecting or building a carrier/programming fixture.
