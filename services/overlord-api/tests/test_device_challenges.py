import base64
import hashlib
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from app.security.proof_of_possession import enrollment_signed_message
from app.services.device_challenges import (
    CHALLENGE_ISSUANCE_WINDOW,
    CHALLENGE_TTL,
    MAX_CHALLENGES_PER_INVITATION,
    complete_device_enrollment,
    issue_device_challenge,
)
from app.services.enrollment import EnrollmentRejected


def b64(value):
    return base64.urlsafe_b64encode(value).decode("ascii").rstrip("=")


class Connection:
    def __init__(self, invitation):
        self.invitation = invitation
        self.challenge = None
        self.challenge_issue_count = 0
        self.node_id = uuid4()
        self.challenge_id = uuid4()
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
        yield Cursor(self)


class Cursor:
    def __init__(self, connection):
        self.c = connection
        self.result = None

    def execute(self, query, params):
        self.c.statements.append((query, params))
        if "FROM node_invitations" in query:
            self.result = self.c.invitation
        elif "SELECT count(*) FROM node_enrollment_challenges" in query:
            self.result = (self.c.challenge_issue_count,)
        elif "INSERT INTO node_enrollment_challenges" in query:
            self.c.challenge_issue_count += 1
            self.c.challenge = {
                "digest": params[0], "invitation_id": params[1],
                "public_key": params[2], "expires": params[4],
                "id": self.c.challenge_id, "consumed": None,
            }
            self.result = (self.c.challenge_id,)
        elif "FROM node_enrollment_challenges" in query:
            item = self.c.challenge
            self.result = (
                (item["id"], item["public_key"], item["expires"], item["consumed"])
                if item and item["digest"] == params[0] and item["invitation_id"] == params[1]
                else None
            )
        elif "INSERT INTO nodes" in query:
            self.result = (self.c.node_id,)
        elif "UPDATE node_enrollment_challenges" in query:
            if self.c.challenge and self.c.challenge["consumed"] is None:
                self.c.challenge["consumed"] = params[0]
                self.result = (self.c.challenge_id,)
            else:
                self.result = None
        elif "UPDATE node_invitations" in query:
            self.c.invitation = (
                self.c.invitation[0], self.c.invitation[1], params[0], self.c.invitation[3]
            )
            self.result = (self.c.invitation[0],)
        elif "INSERT INTO security_audit_events" in query:
            self.result = None

    def fetchone(self):
        value, self.result = self.result, None
        return value


def make_connection(now):
    invitation_id = uuid4()
    token = "a-valid-invitation-token-value-123456"
    conn = Connection((invitation_id, now + timedelta(minutes=30), None, None))
    return conn, invitation_id, token


def test_challenge_issue_stores_digest_not_raw_value_and_binds_invitation_key():
    now = datetime.now(timezone.utc)
    conn, invitation_id, token = make_connection(now)
    key = Ed25519PrivateKey.generate().public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw
    )
    issued = issue_device_challenge(conn, invitation_token=token, public_key=key, now=now)

    raw = base64.urlsafe_b64decode(issued.challenge + "==")
    insert = conn.statements[2][1]
    assert issued.expires_at == now + CHALLENGE_TTL
    assert insert[0] == hashlib.sha256(raw).hexdigest()
    assert issued.challenge not in str(insert)
    assert insert[1:4] == (invitation_id, key, now)
    assert conn.committed
    assert conn.challenge_issue_count == 1


def test_challenge_issuance_is_capped_per_invitation():
    now = datetime.now(timezone.utc)
    conn, _, token = make_connection(now)
    conn.challenge_issue_count = MAX_CHALLENGES_PER_INVITATION
    key = Ed25519PrivateKey.generate().public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw
    )
    with pytest.raises(EnrollmentRejected):
        issue_device_challenge(conn, invitation_token=token, public_key=key, now=now)
    assert conn.rolled_back
    assert not any("INSERT INTO node_enrollment_challenges" in q for q, _ in conn.statements)
    quota_query = next((q, p) for q, p in conn.statements if "SELECT count(*)" in q)
    assert quota_query[1] == (conn.invitation[0], now - CHALLENGE_ISSUANCE_WINDOW)


def test_valid_proof_atomically_consumes_challenge_and_invitation():
    now = datetime.now(timezone.utc)
    conn, _, token = make_connection(now)
    private = Ed25519PrivateKey.generate()
    public = private.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw
    )
    issued = issue_device_challenge(conn, invitation_token=token, public_key=public, now=now)
    challenge_bytes = base64.urlsafe_b64decode(issued.challenge + "==")
    signature = b64(private.sign(enrollment_signed_message(challenge_bytes, token)))

    result = complete_device_enrollment(
        conn, invitation_token=token, challenge=issued.challenge, signature=signature,
        hardware_profile_id="esp32-generic", transport="wifi", now=now,
    )

    assert result.node_id == conn.node_id
    assert conn.challenge["consumed"] == now
    assert conn.invitation[2] == now
    assert conn.committed
    assert any("INSERT INTO nodes" in q for q, _ in conn.statements)
    assert any("INSERT INTO security_audit_events" in q for q, _ in conn.statements)


def test_invalid_signature_does_not_consume_either_credential():
    now = datetime.now(timezone.utc)
    conn, _, token = make_connection(now)
    private = Ed25519PrivateKey.generate()
    public = private.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw
    )
    issued = issue_device_challenge(conn, invitation_token=token, public_key=public, now=now)
    with pytest.raises(EnrollmentRejected):
        complete_device_enrollment(
            conn, invitation_token=token, challenge=issued.challenge, signature=b64(b"x" * 64),
            hardware_profile_id="esp32-generic", transport="wifi", now=now,
        )
    assert conn.rolled_back
    assert conn.challenge["consumed"] is None
    assert conn.invitation[2] is None


def test_challenge_cannot_be_completed_again():
    now = datetime.now(timezone.utc)
    conn, _, token = make_connection(now)
    private = Ed25519PrivateKey.generate()
    public = private.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw
    )
    issued = issue_device_challenge(conn, invitation_token=token, public_key=public, now=now)
    challenge_bytes = base64.urlsafe_b64decode(issued.challenge + "==")
    signature = b64(private.sign(enrollment_signed_message(challenge_bytes, token)))
    complete_device_enrollment(
        conn, invitation_token=token, challenge=issued.challenge, signature=signature,
        hardware_profile_id="esp32-generic", transport="wifi", now=now,
    )
    with pytest.raises(EnrollmentRejected):
        complete_device_enrollment(
            conn, invitation_token=token, challenge=issued.challenge, signature=signature,
            hardware_profile_id="esp32-generic", transport="wifi", now=now,
        )
