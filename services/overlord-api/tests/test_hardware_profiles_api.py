from fastapi.testclient import TestClient

from app.main import app


def test_hardware_board_api_exposes_fail_closed_security_capabilities():
    response = TestClient(app).get("/v1/hardware/boards")

    assert response.status_code == 200
    profiles = response.json()["profiles"]
    assert {
        "esp32-generic",
        "esp32-s2-generic",
        "esp32-s3-generic",
        "esp32-c3-generic",
        "esp32-c6-generic",
    } <= {profile["profile_id"] for profile in profiles}

    for profile in profiles:
        assert profile["board_security_profile_validated"] is False
        assert profile["nvs_key_protection_validated"] is False
        assert profile["secure_boot_required"] is True
        assert profile["flash_encryption_required"] is True
        assert profile["persistent_identity_storage_allowed"] is False
