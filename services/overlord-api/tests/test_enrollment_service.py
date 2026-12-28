from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest

from app.security.invitations import hash_invitation_token
from app.services.enrollment import EnrollmentRejected, consume_invitation


class FakeConnection:
    def __init__(self, invitation=None, fail_audit=False):
        self.invitation = invitation
        self.fail_audit = fail_audit
        self.statements = []
        self.committed = False
        self.rolled_back = False
        self.node_id = uuid4()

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
        if "FROM node_invitations" in query:
            self.result = self.connection.invitation
        elif "INSERT INTO nodes" in query:
            self.result = (self.connection.node_id,)
        elif "UPDATE node_invitations" in query:
            self.result = (uuid4(),)
        elif "INSERT INTO security_audit_events" in query:
            if self.connection.fail_audit:
                raise RuntimeError("simulated audit storage failure")
            self.result = None

    def fetchone(self):
        result, self.result = self.result, None
        return result


def test_enrollment_consumes_invitation_and_creates_pending_node():
    now = datetime.now(timezone.utc)
    invitation_id = uuid4()
    connection = FakeConnection((invitation_id, now + timedelta(minutes=5), None, None))

    result = consume_invitation(
        connection,
        invitation_token="a-valid-invitation-token-value-123456",
        hardware_profile_id="esp32-generic",
        transport="wifi",
        now=now,
    )

    assert result.node_id == connection.node_id
    assert result.submitted_at == now
    assert connection.committed
    assert not connection.rolled_back
    assert len(connection.statements) == 4
    assert connection.statements[0][1] == (
        hash_invitation_token("a-valid-invitation-token-value-123456"),
    )
    assert connection.statements[1][1] == ("esp32-generic", "wifi", None)


@pytest.mark.parametrize(
    "invitation",
    [
        None,
        (uuid4(), datetime.now(timezone.utc) - timedelta(seconds=1), None, None),
        (uuid4(), datetime.now(timezone.utc) + timedelta(minutes=5), datetime.now(timezone.utc), None),
        (uuid4(), datetime.now(timezone.utc) + timedelta(minutes=5), None, datetime.now(timezone.utc)),
    ],
)
def test_unavailable_invitation_is_rejected_without_writes(invitation):
    connection = FakeConnection(invitation)
    with pytest.raises(EnrollmentRejected):
        consume_invitation(
            connection,
            invitation_token="a-valid-invitation-token-value-123456",
            hardware_profile_id="esp32-generic",
            transport="wifi",
        )
    assert connection.rolled_back
    assert len(connection.statements) == 1


def test_audit_failure_rolls_back_invitation_and_node_writes():
    now = datetime.now(timezone.utc)
    connection = FakeConnection(
        (uuid4(), now + timedelta(minutes=5), None, None), fail_audit=True
    )
    with pytest.raises(RuntimeError):
        consume_invitation(
            connection,
            invitation_token="a-valid-invitation-token-value-123456",
            hardware_profile_id="esp32-generic",
            transport="wifi",
            now=now,
        )
    assert connection.rolled_back
    assert not connection.committed
    assert len(connection.statements) == 4
