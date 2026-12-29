from uuid import uuid4

from fastapi.testclient import TestClient

from app import main


def test_admin_can_list_credential_metadata_without_secrets(monkeypatch):
    node_id = uuid4()
    credential_id = uuid4()
    observed = {}

    def list_credentials(connection, *, node_id):
        observed["node_id"] = node_id
        return [{
            "credential_id": str(credential_id),
            "created_at": "2026-12-29T12:00:00Z",
            "expires_at": None,
            "last_used_at": None,
            "revoked_at": None,
            "active": True,
        }]

    monkeypatch.setattr(main, "list_node_credentials", list_credentials)
    main.app.dependency_overrides[main.require_admin] = lambda: "test-admin"
    main.app.dependency_overrides[main.database_connection] = lambda: object()
    try:
        with TestClient(main.app) as client:
            response = client.get(f"/v1/nodes/{node_id}/credentials")
        assert response.status_code == 200
        assert response.json()["credentials"][0]["credential_id"] == str(credential_id)
        assert '"credential":' not in response.text
        assert "digest" not in response.text
        assert observed["node_id"] == node_id
    finally:
        main.app.dependency_overrides.clear()


def test_admin_can_revoke_one_credential(monkeypatch):
    node_id = uuid4()
    credential_id = uuid4()
    observed = {}

    def revoke(connection, *, node_id, credential_id, actor):
        observed.update(node_id=node_id, credential_id=credential_id, actor=actor)
        return True

    monkeypatch.setattr(main, "revoke_node_credential", revoke)
    main.app.dependency_overrides[main.require_admin] = lambda: "test-admin"
    main.app.dependency_overrides[main.database_connection] = lambda: object()
    try:
        with TestClient(main.app) as client:
            response = client.post(
                f"/v1/nodes/{node_id}/credentials/{credential_id}/revoke"
            )
        assert response.status_code == 200
        assert response.json() == {
            "node_id": str(node_id),
            "credential_id": str(credential_id),
            "revoked": True,
        }
        assert observed == {
            "node_id": node_id,
            "credential_id": credential_id,
            "actor": "test-admin",
        }
    finally:
        main.app.dependency_overrides.clear()


def test_admin_credential_revoke_returns_not_found_when_not_revocable(monkeypatch):
    node_id = uuid4()
    credential_id = uuid4()
    monkeypatch.setattr(main, "revoke_node_credential", lambda *args, **kwargs: False)
    main.app.dependency_overrides[main.require_admin] = lambda: "test-admin"
    main.app.dependency_overrides[main.database_connection] = lambda: object()
    try:
        with TestClient(main.app) as client:
            response = client.post(
                f"/v1/nodes/{node_id}/credentials/{credential_id}/revoke"
            )
        assert response.status_code == 404
    finally:
        main.app.dependency_overrides.clear()
