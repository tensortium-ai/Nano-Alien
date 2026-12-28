from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_healthz_reports_live_process() -> None:
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "nano-alien-overlord",
    }


def test_overlord_status_identifies_role() -> None:
    response = client.get("/v1/overlord/status")
    assert response.status_code == 200
    assert response.json()["role"] == "OVERLORD"
    assert response.json()["status"] == "starting"
