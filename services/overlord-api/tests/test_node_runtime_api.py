from datetime import datetime, timezone
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app import main


@pytest.fixture
def client():
    main.app.dependency_overrides[main.database_connection] = lambda: object()
    with TestClient(main.app) as test_client:
        yield test_client
    main.app.dependency_overrides.clear()


def test_heartbeat_requires_bearer_credential(client, monkeypatch):
    called = False

    def authenticate(connection, token):
        nonlocal called
        called = True
        return None

    monkeypatch.setattr(main, "authenticate_node_credential", authenticate)
    response = client.post("/v1/nodes/self/heartbeat", json={})
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"
    assert called is False

    response = client.post(
        "/v1/nodes/self/heartbeat",
        headers={"Authorization": "Bearer invalid"},
        json={},
    )
    assert response.status_code == 401
    assert called is True


def test_heartbeat_uses_authenticated_identity_and_limited_fields(client, monkeypatch):
    node_id = uuid4()
    observed = {}

    monkeypatch.setattr(main, "authenticate_node_credential", lambda connection, token: node_id)

    def heartbeat(connection, **kwargs):
        observed.update(kwargs)
        return {
            "node_id": str(node_id),
            "state": "active",
            "last_seen_at": datetime(2026, 12, 29, tzinfo=timezone.utc),
            "firmware_version": kwargs["firmware_version"],
            "transport": kwargs["transport"],
        }

    monkeypatch.setattr(main, "heartbeat_node", heartbeat)
    response = client.post(
        "/v1/nodes/self/heartbeat",
        headers={"Authorization": "Bearer one-time-issued-secret"},
        json={"firmware_version": "0.2.0", "transport": "wifi"},
    )
    assert response.status_code == 200
    assert response.json()["node_id"] == str(node_id)
    assert observed == {
        "node_id": node_id,
        "firmware_version": "0.2.0",
        "transport": "wifi",
    }


def test_heartbeat_rejects_unknown_fields(client, monkeypatch):
    monkeypatch.setattr(main, "authenticate_node_credential", lambda connection, token: uuid4())
    response = client.post(
        "/v1/nodes/self/heartbeat",
        headers={"Authorization": "Bearer valid"},
        json={"state": "admin", "node_id": str(uuid4())},
    )
    assert response.status_code == 422


def test_self_read_is_scoped_to_authenticated_node(client, monkeypatch):
    node_id = uuid4()
    monkeypatch.setattr(main, "authenticate_node_credential", lambda connection, token: node_id)
    expected = {"node_id": str(node_id), "state": "active", "hardware_profile_id": "esp32-s3-generic"}
    observed = {}

    def read_self(connection, *, node_id):
        observed["node_id"] = node_id
        return expected

    monkeypatch.setattr(main, "get_node_self", read_self)
    response = client.get(
        "/v1/nodes/self/profile",
        headers={"Authorization": "Bearer valid"},
    )
    assert response.status_code == 200
    assert response.json() == expected
    assert observed["node_id"] == node_id
