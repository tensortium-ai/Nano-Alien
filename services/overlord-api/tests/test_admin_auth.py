from fastapi.testclient import TestClient

from app.main import app
from app.security.admin import require_admin


client = TestClient(app)


def test_admin_routes_fail_closed_when_authentication_not_configured(monkeypatch):
    monkeypatch.delenv("NANO_ALIEN_ADMIN_TOKEN", raising=False)
    response = client.post("/v1/invitations", json={"lifetime_minutes": 30})
    assert response.status_code == 503


def test_admin_routes_reject_missing_or_invalid_bearer_token(monkeypatch):
    monkeypatch.setenv("NANO_ALIEN_ADMIN_TOKEN", "expected-secret-value")
    assert client.post("/v1/invitations", json={}).status_code == 401
    response = client.post(
        "/v1/invitations",
        headers={"Authorization": "Bearer wrong-secret"},
        json={},
    )
    assert response.status_code == 401


def test_admin_dependency_accepts_configured_bearer_token(monkeypatch):
    monkeypatch.setenv("NANO_ALIEN_ADMIN_TOKEN", "expected-secret-value")
    assert require_admin("Bearer expected-secret-value") == "bootstrap-admin"
