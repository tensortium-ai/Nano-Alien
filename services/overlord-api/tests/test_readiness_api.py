from fastapi.testclient import TestClient

from app import main


class FakeResult:
    def __init__(self, value):
        self.value = value

    def fetchone(self):
        return (self.value,)


class FakeConnection:
    def __init__(self, ready):
        self.ready = ready

    def execute(self, query):
        assert query == "SELECT to_regclass('public.schema_migrations') IS NOT NULL"
        return FakeResult(self.ready)


def make_client(ready):
    main.app.dependency_overrides[main.database_connection] = lambda: FakeConnection(ready)
    return TestClient(main.app)


def test_readyz_succeeds_only_after_schema_initialization():
    client = make_client(True)
    try:
        response = client.get("/readyz")
        assert response.status_code == 200
        assert response.json() == {"status": "ready"}
    finally:
        main.app.dependency_overrides.clear()


def test_readyz_returns_service_unavailable_before_migrations():
    client = make_client(False)
    try:
        response = client.get("/readyz")
        assert response.status_code == 503
        assert response.json()["detail"] == "Database schema is not ready"
    finally:
        main.app.dependency_overrides.clear()


def test_overlord_status_reports_degraded_until_schema_is_initialized():
    client = make_client(False)
    try:
        response = client.get("/v1/overlord/status")
        assert response.status_code == 200
        assert response.json()["status"] == "degraded"
    finally:
        main.app.dependency_overrides.clear()


def test_overlord_status_reports_ready_after_schema_initialization():
    client = make_client(True)
    try:
        response = client.get("/v1/overlord/status")
        assert response.status_code == 200
        assert response.json()["status"] == "ready"
    finally:
        main.app.dependency_overrides.clear()
