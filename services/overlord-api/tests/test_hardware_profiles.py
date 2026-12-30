from app.hardware.profiles import get_board_profile, list_board_profiles


def test_registry_has_unique_stable_profile_ids():
    profiles = list_board_profiles()
    ids = [profile.profile_id for profile in profiles]
    assert len(ids) == len(set(ids))
    assert {"esp32-generic", "esp32-s2-generic", "esp32-s3-generic", "esp32-c3-generic", "esp32-c6-generic"} <= set(ids)


def test_profiles_do_not_assume_flash_layout_or_pinout():
    for profile in list_board_profiles():
        assert profile.flash_policy == "detect-and-verify-at-provisioning"
        assert profile.partition_policy == "must-match-signed-firmware-manifest"
        assert profile.pin_power_policy == "requires-exact-board-profile-before-peripheral-use"


def test_unknown_profile_is_not_guessed():
    assert get_board_profile("esp32-s3-devkit") is None
    assert get_board_profile("made-up-board") is None


def test_silicon_specific_radio_capabilities_are_distinct():
    classic = get_board_profile("esp32-generic")
    c6 = get_board_profile("esp32-c6-generic")
    assert classic is not None and "bluetooth-classic" in classic.radio_capabilities
    assert c6 is not None and "ieee-802.15.4" in c6.radio_capabilities
    assert "bluetooth-classic" not in c6.radio_capabilities


def test_generic_profiles_fail_closed_for_persistent_identity_security():
    for profile in list_board_profiles():
        public = profile.public_dict()
        assert public["board_security_profile_validated"] is False
        assert public["nvs_key_protection_validated"] is False
        assert public["secure_boot_required"] is True
        assert public["flash_encryption_required"] is True
        assert public["persistent_identity_storage_allowed"] is False
