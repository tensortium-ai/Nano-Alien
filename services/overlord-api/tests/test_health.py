from fastapi.testclient import TestClient

from app import main


class FakeResult:
    def fetchone(self):
        return (True,)


class FakeConnection:
    def execute(self, query):
        assert query == "SELECT to_regclass('public.schema_migrations') IS NOT NULL"
        return FakeResult()


client = TestClient(main.app)


def test_healthz_reports_live_process() -> None:
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "nano-alien-overlord",
    }


def test_overlord_status_identifies_role() -> None:
    main.app.dependency_overrides[main.database_connection] = lambda: FakeConnection()
    try:
        response = client.get("/v1/overlord/status")
        assert response.status_code == 200
        assert response.json()["role"] == "OVERLORD"
        assert response.json()["status"] == "ready"
    finally:
        main.app.dependency_overrides.clear()
