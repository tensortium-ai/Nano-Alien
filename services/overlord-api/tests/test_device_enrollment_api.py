from datetime import datetime, timezone
from uuid import uuid4
import base64

import pytest
from fastapi.testclient import TestClient

from app import main
from app.services.device_challenges import IssuedChallenge
from app.services.enrollment import EnrollmentRejected, PendingEnrollment
from app.services.request_limits import RequestLimitExceeded


@pytest.fixture
def client():
    main.app.dependency_overrides[main.database_connection] = lambda: object()
    with TestClient(main.app) as test_client:
        yield test_client
    main.app.dependency_overrides.clear()


def test_challenge_endpoint_issues_bound_challenge(client, monkeypatch):
    public_key = bytes(range(32))
    encoded_key = base64.urlsafe_b64encode(public_key).decode().rstrip("=")
    expires = datetime(2026, 12, 29, 12, 5, tzinfo=timezone.utc)
    issued = IssuedChallenge(uuid4(), "c" * 43, expires)
    observed = {}

    def consume(*args, **kwargs):
        observed["budget"] = kwargs

    def issue(connection, *, invitation_token, public_key):
        observed["issue"] = (invitation_token, public_key)
        return issued

    monkeypatch.setattr(main, "consume_request_budget", consume)
    monkeypatch.setattr(main, "issue_device_challenge", issue)

    response = client.post(
        "/v1/nodes/enrollment/challenge",
        json={"invitation_token": "i" * 40, "public_key": encoded_key},
    )

    assert response.status_code == 201
    assert response.json() == {
        "challenge_id": str(issued.challenge_id),
        "challenge": issued.challenge,
        "expires_at": expires.isoformat(),
    }
    assert observed["issue"] == ("i" * 40, public_key)
    assert observed["budget"]["route"] == "challenge"
    assert observed["budget"]["limit"] == 10


def test_challenge_endpoint_rejects_malformed_base64_key(client, monkeypatch):
    monkeypatch.setattr(main, "consume_request_budget", lambda *a, **k: None)
    response = client.post(
        "/v1/nodes/enrollment/challenge",
        json={"invitation_token": "i" * 40, "public_key": "!" * 43},
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "Invitation or enrollment proof is invalid"


def test_challenge_endpoint_uses_socket_peer_not_forwarded_header(client, monkeypatch):
    public_key = base64.urlsafe_b64encode(bytes(range(32))).decode().rstrip("=")
    observed = {}

    def consume(connection, **kwargs):
        observed.update(kwargs)

    def issue(connection, *, invitation_token, public_key):
        return IssuedChallenge(
            uuid4(), "c" * 43, datetime(2026, 12, 29, 12, 5, tzinfo=timezone.utc)
        )

    monkeypatch.setattr(main, "consume_request_budget", consume)
    monkeypatch.setattr(main, "issue_device_challenge", issue)
    response = client.post(
        "/v1/nodes/enrollment/challenge",
        headers={"X-Forwarded-For": "203.0.113.99"},
        json={"invitation_token": "i" * 40, "public_key": public_key},
    )
    assert response.status_code == 201
    assert observed["client_address"] == "testclient"
    assert observed["client_address"] != "203.0.113.99"


def test_challenge_endpoint_fails_closed_when_rate_limit_secret_missing(client, monkeypatch):
    def unavailable(*args, **kwargs):
        raise RuntimeError("NANO_ALIEN_RATE_LIMIT_SECRET is not configured")

    monkeypatch.setattr(main, "consume_request_budget", unavailable)
    response = client.post(
        "/v1/nodes/enrollment/challenge",
        json={"invitation_token": "i" * 40, "public_key": "A" * 43},
    )
    assert response.status_code == 503
    assert response.json()["detail"] == "Enrollment service unavailable"


def test_challenge_endpoint_maps_rate_limit_to_429(client, monkeypatch):
    def limited(*args, **kwargs):
        raise RequestLimitExceeded("too many")

    monkeypatch.setattr(main, "consume_request_budget", limited)
    response = client.post(
        "/v1/nodes/enrollment/challenge",
        json={"invitation_token": "i" * 40, "public_key": "A" * 43},
    )
    assert response.status_code == 429


def test_completion_endpoint_returns_pending_node(client, monkeypatch):
    node_id = uuid4()
    submitted = datetime(2026, 12, 29, 12, 0, tzinfo=timezone.utc)
    pending = PendingEnrollment(node_id=node_id, submitted_at=submitted)
    observed = {}

    def consume(*args, **kwargs):
        observed["budget"] = kwargs

    def complete(connection, **kwargs):
        observed["completion"] = kwargs
        return pending

    monkeypatch.setattr(main, "consume_request_budget", consume)
    monkeypatch.setattr(main, "complete_device_enrollment", complete)

    response = client.post(
        "/v1/nodes/enrollment/complete",
        json={
            "invitation_token": "i" * 40,
            "challenge": "c" * 43,
            "signature": "s" * 86,
            "hardware_profile_id": "esp32-s3-generic",
            "transport": "wifi",
            "firmware_version": "0.1.0",
        },
    )

    assert response.status_code == 201
    assert response.json() == {
        "node_id": str(node_id),
        "state": "pending_approval",
        "submitted_at": submitted.isoformat(),
    }
    assert observed["completion"]["hardware_profile_id"] == "esp32-s3-generic"
    assert observed["completion"]["transport"] == "wifi"
    assert observed["budget"]["route"] == "complete"
    assert observed["budget"]["limit"] == 20


def test_completion_endpoint_hides_proof_rejection_details(client, monkeypatch):
    monkeypatch.setattr(main, "consume_request_budget", lambda *a, **k: None)

    def reject(*args, **kwargs):
        raise EnrollmentRejected("specific internal reason")

    monkeypatch.setattr(main, "complete_device_enrollment", reject)
    response = client.post(
        "/v1/nodes/enrollment/complete",
        json={
            "invitation_token": "i" * 40,
            "challenge": "c" * 43,
            "signature": "s" * 86,
            "hardware_profile_id": "esp32-s3-generic",
            "transport": "wifi",
        },
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "Invitation or enrollment proof is invalid"
    assert "specific internal reason" not in response.text


def test_completion_endpoint_rejects_unknown_hardware_profile_before_service_call(client, monkeypatch):
    monkeypatch.setattr(main, "consume_request_budget", lambda *a, **k: None)
    called = False

    def complete(*args, **kwargs):
        nonlocal called
        called = True
        raise AssertionError("enrollment service must not run for unknown profiles")

    monkeypatch.setattr(main, "complete_device_enrollment", complete)
    response = client.post(
        "/v1/nodes/enrollment/complete",
        json={
            "invitation_token": "i" * 40,
            "challenge": "c" * 43,
            "signature": "s" * 86,
            "hardware_profile_id": "unknown-board-model",
            "transport": "wifi",
        },
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "Unsupported hardware profile"
    assert called is False


def test_hardware_profile_endpoint_lists_supported_profiles(client):
    response = client.get("/v1/hardware/boards")
    assert response.status_code == 200
    profiles = {item["profile_id"]: item for item in response.json()["profiles"]}
    assert "esp32-s3-generic" in profiles
    assert profiles["esp32-c6-generic"]["chip_target"] == "esp32c6"
    assert profiles["esp32-c6-generic"]["radio_capabilities"] == ["wifi-6-2.4ghz", "ble", "ieee-802.15.4"]
