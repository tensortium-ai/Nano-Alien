"""Conservative, extensible ESP32-family enrollment profile registry.

These generic profiles identify silicon families, not exact carrier-board wiring.
Flash geometry and board-specific pin/power constraints must be established by
firmware/build metadata before flashing or enabling peripherals.
"""
from dataclasses import asdict, dataclass


@dataclass(frozen=True, slots=True)
class BoardProfile:
    profile_id: str
    display_name: str
    chip_target: str
    radio_capabilities: tuple[str, ...]
    interfaces: tuple[str, ...]
    flash_policy: str
    partition_policy: str
    pin_power_policy: str
    abi: str
    board_security_profile_validated: bool = False
    nvs_key_protection_validated: bool = False
    secure_boot_required: bool = True
    flash_encryption_required: bool = True
    persistent_identity_storage_allowed: bool = False

    def public_dict(self) -> dict[str, object]:
        value = asdict(self)
        value["radio_capabilities"] = list(self.radio_capabilities)
        value["interfaces"] = list(self.interfaces)
        return value


# Generic family profiles deliberately avoid claiming a specific flash size,
# partition map, pinout, or power budget for every board in a silicon family.
_PROFILES = (
    BoardProfile(
        profile_id="esp32-generic",
        display_name="ESP32 family (generic module/board)",
        chip_target="esp32",
        radio_capabilities=("wifi-2.4ghz", "bluetooth-classic", "ble"),
        interfaces=("gpio", "i2c", "spi", "uart", "adc", "pwm"),
        flash_policy="detect-and-verify-at-provisioning",
        partition_policy="must-match-signed-firmware-manifest",
        pin_power_policy="requires-exact-board-profile-before-peripheral-use",
        abi="nano-alien-drone-v1",
    ),
    BoardProfile(
        profile_id="esp32-s2-generic",
        display_name="ESP32-S2 family (generic module/board)",
        chip_target="esp32s2",
        radio_capabilities=("wifi-2.4ghz",),
        interfaces=("gpio", "i2c", "spi", "uart", "adc", "pwm", "usb-otg"),
        flash_policy="detect-and-verify-at-provisioning",
        partition_policy="must-match-signed-firmware-manifest",
        pin_power_policy="requires-exact-board-profile-before-peripheral-use",
        abi="nano-alien-drone-v1",
    ),
    BoardProfile(
        profile_id="esp32-s3-generic",
        display_name="ESP32-S3 family (generic module/board)",
        chip_target="esp32s3",
        radio_capabilities=("wifi-2.4ghz", "ble"),
        interfaces=("gpio", "i2c", "spi", "uart", "adc", "pwm", "usb-otg"),
        flash_policy="detect-and-verify-at-provisioning",
        partition_policy="must-match-signed-firmware-manifest",
        pin_power_policy="requires-exact-board-profile-before-peripheral-use",
        abi="nano-alien-drone-v1",
    ),
    BoardProfile(
        profile_id="esp32-c3-generic",
        display_name="ESP32-C3 family (generic module/board)",
        chip_target="esp32c3",
        radio_capabilities=("wifi-2.4ghz", "ble"),
        interfaces=("gpio", "i2c", "spi", "uart", "adc", "pwm"),
        flash_policy="detect-and-verify-at-provisioning",
        partition_policy="must-match-signed-firmware-manifest",
        pin_power_policy="requires-exact-board-profile-before-peripheral-use",
        abi="nano-alien-drone-v1",
    ),
    BoardProfile(
        profile_id="esp32-c6-generic",
        display_name="ESP32-C6 family (generic module/board)",
        chip_target="esp32c6",
        radio_capabilities=("wifi-6-2.4ghz", "ble", "ieee-802.15.4"),
        interfaces=("gpio", "i2c", "spi", "uart", "adc", "pwm"),
        flash_policy="detect-and-verify-at-provisioning",
        partition_policy="must-match-signed-firmware-manifest",
        pin_power_policy="requires-exact-board-profile-before-peripheral-use",
        abi="nano-alien-drone-v1",
    ),
)

BOARD_PROFILES: dict[str, BoardProfile] = {profile.profile_id: profile for profile in _PROFILES}


def get_board_profile(profile_id: str) -> BoardProfile | None:
    """Return a known profile, without guessing or normalizing unknown IDs."""
    return BOARD_PROFILES.get(profile_id)


def list_board_profiles() -> tuple[BoardProfile, ...]:
    return _PROFILES
