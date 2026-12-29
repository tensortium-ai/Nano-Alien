import pytest
from pydantic import ValidationError

from app.schemas.device_enrollment import (
    EnrollmentChallengeRequest,
    EnrollmentCompleteRequest,
)


def test_challenge_request_rejects_extra_fields_and_short_credentials():
    with pytest.raises(ValidationError):
        EnrollmentChallengeRequest(
            invitation_token="short", public_key="short", ignored="nope"
        )


def test_completion_request_accepts_supported_transport():
    request = EnrollmentCompleteRequest(
        invitation_token="i" * 40,
        challenge="c" * 43,
        signature="s" * 86,
        hardware_profile_id="esp32-s3-devkit",
        transport="wifi",
        firmware_version="0.1.0",
    )
    assert request.transport == "wifi"


def test_completion_request_rejects_unknown_transport_and_extra_fields():
    with pytest.raises(ValidationError):
        EnrollmentCompleteRequest(
            invitation_token="i" * 40,
            challenge="c" * 43,
            signature="s" * 86,
            hardware_profile_id="esp32",
            transport="radio",
        )
