from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest

from app.security.invitations import hash_invitation_token
from app.services.invitations import issue_invitation, revoke_invitation


class FakeConnection:
    def __init__(self, *, invitation_id=None, revokeable=True, fail_audit=False):
        self.invitation_id = invitation_id or uuid4()
        self.revokeable = revokeable
        self.fail_audit = fail_audit
        self.statements = []
        self.committed = False
        self.rolled_back = False

    @contextmanager
    def transaction(self):
        try:
            yield
            self.committed = True
        except Exception:
            self.rolled_back = True
            raise

    @contextmanager
    def cursor(self):
        yield FakeCursor(self)


class FakeCursor:
    def __init__(self, connection):
        self.connection = connection
        self.result = None

    def execute(self, query, params):
        self.connection.statements.append((query, params))
        if "INSERT INTO node_invitations" in query:
            self.result = (self.connection.invitation_id,)
        elif "UPDATE node_invitations" in query:
            self.result = (self.connection.invitation_id,) if self.connection.revokeable else None
        elif "INSERT INTO security_audit_events" in query:
            if self.connection.fail_audit:
                raise RuntimeError("simulated audit storage failure")
            self.result = None

    def fetchone(self):
        result, self.result = self.result, None
        return result


def test_issue_invitation_persists_only_digest_and_audits():
    now = datetime(2026, 1, 2, 3, 4, tzinfo=timezone.utc)
    connection = FakeConnection()

    issued = issue_invitation(
        connection, created_by="bootstrap-admin", lifetime_minutes=60, now=now
    )

    assert issued.invitation_id == connection.invitation_id
    assert issued.expires_at == now + timedelta(minutes=60)
    assert issued.token
    insert_query, insert_params = connection.statements[0]
    assert "INSERT INTO node_invitations" in insert_query
    assert insert_params[0] == hash_invitation_token(issued.token)
    assert issued.token not in insert_params
    assert insert_params[1:] == ("bootstrap-admin", now, issued.expires_at)
    assert connection.statements[1][1][1] == "INVITATION.CREATED"
    assert connection.committed
    assert not connection.rolled_back


@pytest.mark.parametrize("lifetime", [0, -1, 10081])
def test_issue_invitation_rejects_invalid_lifetime(lifetime):
    connection = FakeConnection()
    with pytest.raises(ValueError):
        issue_invitation(connection, created_by="admin", lifetime_minutes=lifetime)
    assert not connection.statements


def test_issue_invitation_rejects_naive_timestamp():
    connection = FakeConnection()
    with pytest.raises(ValueError, match="timezone-aware"):
        issue_invitation(
            connection,
            created_by="admin",
            lifetime_minutes=10,
            now=datetime(2026, 1, 1),
        )
    assert not connection.statements


def test_issue_invitation_rolls_back_if_audit_insert_fails():
    connection = FakeConnection(fail_audit=True)
    with pytest.raises(RuntimeError, match="audit storage failure"):
        issue_invitation(connection, created_by="admin", lifetime_minutes=10)
    assert connection.rolled_back
    assert not connection.committed
    assert len(connection.statements) == 2


def test_revoke_invitation_updates_and_audits_atomically():
    connection = FakeConnection()
    invitation_id = connection.invitation_id

    assert revoke_invitation(connection, invitation_id=invitation_id, actor="admin")

    update_query, update_params = connection.statements[0]
    assert "UPDATE node_invitations" in update_query
    assert "consumed_at IS NULL" in update_query
    assert update_params == (invitation_id,)
    assert connection.statements[1][1][1] == "INVITATION.REVOKED"
    assert connection.statements[1][1][:3] == ("admin", "INVITATION.REVOKED", invitation_id)
    assert connection.committed
    assert not connection.rolled_back


def test_revoke_invitation_returns_false_when_not_revokeable():
    connection = FakeConnection(revokeable=False)

    assert not revoke_invitation(
        connection, invitation_id=connection.invitation_id, actor="admin"
    )
    assert len(connection.statements) == 1
    assert connection.committed


def test_revoke_invitation_rolls_back_if_audit_insert_fails():
    connection = FakeConnection(fail_audit=True)
    with pytest.raises(RuntimeError, match="audit storage failure"):
        revoke_invitation(
            connection, invitation_id=connection.invitation_id, actor="admin"
        )
    assert connection.rolled_back
    assert not connection.committed


@pytest.mark.parametrize("actor", ["", "x" * 201])
def test_revoke_invitation_rejects_invalid_actor(actor):
    connection = FakeConnection()
    with pytest.raises(ValueError, match="actor"):
        revoke_invitation(
            connection, invitation_id=connection.invitation_id, actor=actor
        )
    assert not connection.statements
