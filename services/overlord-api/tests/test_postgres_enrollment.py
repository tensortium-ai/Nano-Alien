"""End-to-end enrollment service checks against disposable PostgreSQL."""
import base64
import hashlib
import os
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import psycopg
import pytest
from psycopg import sql
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from app.migrate import apply_migrations
from app.security.proof_of_possession import enrollment_signed_message
from app.services.device_challenges import (
    complete_device_enrollment,
    issue_device_challenge,
)
from app.services.enrollment import EnrollmentRejected
from app.services.invitations import issue_invitation


@pytest.fixture
def enrollment_db():
    database_url = os.getenv("TEST_DATABASE_URL")
    if not database_url:
        pytest.skip("TEST_DATABASE_URL is not configured")
    schema = f"enrollment_test_{uuid4().hex}"
    with psycopg.connect(database_url, autocommit=True) as connection:
        connection.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
        connection.execute(sql.SQL("SET search_path TO {}").format(sql.Identifier(schema)))
        try:
            migrations = Path(__file__).resolve().parents[1] / "migrations"
            apply_migrations(connection, migrations)
            yield connection
        finally:
            connection.execute("SET search_path TO public")
            connection.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))


def _keypair():
    private = Ed25519PrivateKey.generate()
    public = private.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    return private, public


def _encoded(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def test_database_backed_enrollment_consumes_invitation_and_challenge_atomically(enrollment_db):
    now = datetime(2026, 12, 29, 12, 0, tzinfo=timezone.utc)
    invitation = issue_invitation(
        enrollment_db, created_by="integration-test", lifetime_minutes=60, now=now
    )
    private, public = _keypair()
    issued = issue_device_challenge(
        enrollment_db, invitation_token=invitation.token, public_key=public, now=now
    )
    raw_challenge = base64.urlsafe_b64decode(issued.challenge + "=" * (-len(issued.challenge) % 4))
    signature = private.sign(enrollment_signed_message(raw_challenge, invitation.token))

    pending = complete_device_enrollment(
        enrollment_db,
        invitation_token=invitation.token,
        challenge=issued.challenge,
        signature=_encoded(signature),
        hardware_profile_id="esp32-s3-generic",
        transport="wifi",
        firmware_version="0.1.0",
        now=now,
    )

    assert pending.node_id is not None
    node = enrollment_db.execute(
        "SELECT state, credential_fingerprint FROM nodes WHERE id = %s",
        (pending.node_id,),
    ).fetchone()
    assert node == ("pending_approval", hashlib.sha256(public).hexdigest())
    assert enrollment_db.execute(
        "SELECT consumed_at IS NOT NULL FROM node_invitations WHERE id = %s",
        (invitation.invitation_id,),
    ).fetchone() == (True,)
    assert enrollment_db.execute(
        "SELECT consumed_at IS NOT NULL FROM node_enrollment_challenges WHERE id = %s",
        (issued.challenge_id,),
    ).fetchone() == (True,)
    assert enrollment_db.execute(
        "SELECT count(*) FROM security_audit_events WHERE event_type = 'NODE.ENROLLMENT_PROOF_VERIFIED'"
    ).fetchone() == (1,)
    # Neither one-time secret is stored in plaintext.
    assert enrollment_db.execute(
        "SELECT count(*) FROM node_invitations WHERE token_digest = %s",
        (invitation.token,),
    ).fetchone() == (0,)
    assert enrollment_db.execute(
        "SELECT challenge_digest FROM node_enrollment_challenges WHERE id = %s",
        (issued.challenge_id,),
    ).fetchone()[0].strip() == hashlib.sha256(raw_challenge).hexdigest()

    with pytest.raises(EnrollmentRejected):
        complete_device_enrollment(
            enrollment_db,
            invitation_token=invitation.token,
            challenge=issued.challenge,
            signature=_encoded(signature),
            hardware_profile_id="esp32-s3-generic",
            transport="wifi",
            now=now,
        )
    assert enrollment_db.execute("SELECT count(*) FROM nodes").fetchone() == (1,)


def test_malformed_signature_is_rejected_without_partial_writes(enrollment_db):
    now = datetime(2026, 12, 29, 12, 0, tzinfo=timezone.utc)
    invitation = issue_invitation(
        enrollment_db, created_by="integration-test", lifetime_minutes=60, now=now
    )
    _, public = _keypair()
    issued = issue_device_challenge(
        enrollment_db, invitation_token=invitation.token, public_key=public, now=now
    )

    with pytest.raises(EnrollmentRejected):
        complete_device_enrollment(
            enrollment_db,
            invitation_token=invitation.token,
            challenge=issued.challenge,
            signature="!" * 86,
            hardware_profile_id="esp32-s3-generic",
            transport="wifi",
            now=now,
        )

    assert enrollment_db.execute("SELECT count(*) FROM nodes").fetchone() == (0,)
    assert enrollment_db.execute(
        "SELECT consumed_at FROM node_invitations WHERE id = %s",
        (invitation.invitation_id,),
    ).fetchone() == (None,)
    assert enrollment_db.execute(
        "SELECT consumed_at FROM node_enrollment_challenges WHERE id = %s",
        (issued.challenge_id,),
    ).fetchone() == (None,)



def test_admin_approval_issues_hashed_one_time_credential_and_revokes_it(enrollment_db):
    from app.services.nodes import approve_node, authenticate_node_credential, revoke_node

    now = datetime(2026, 12, 29, 12, 0, tzinfo=timezone.utc)
    invitation = issue_invitation(enrollment_db, created_by="integration-test", lifetime_minutes=60, now=now)
    private, public = _keypair()
    issued = issue_device_challenge(enrollment_db, invitation_token=invitation.token, public_key=public, now=now)
    raw_challenge = base64.urlsafe_b64decode(issued.challenge + "=" * (-len(issued.challenge) % 4))
    signature = private.sign(enrollment_signed_message(raw_challenge, invitation.token))
    pending = complete_device_enrollment(
        enrollment_db,
        invitation_token=invitation.token,
        challenge=issued.challenge,
        signature=_encoded(signature),
        hardware_profile_id="esp32-s3-generic",
        transport="wifi",
        now=now,
    )

    approved = approve_node(
        enrollment_db,
        node_id=pending.node_id,
        actor="bootstrap-admin",
        scopes=["node:heartbeat", "node:read:self"],
        now=now,
    )
    assert approved is not None
    assert approved.credential
    assert approved.credential not in enrollment_db.execute(
        "SELECT credential_digest FROM node_credentials WHERE node_id = %s",
        (pending.node_id,),
    ).fetchone()[0]
    digest = hashlib.sha256(approved.credential.encode("ascii")).hexdigest()
    assert enrollment_db.execute(
        "SELECT credential_digest FROM node_credentials WHERE node_id = %s",
        (pending.node_id,),
    ).fetchone()[0].strip() == digest
    assert authenticate_node_credential(enrollment_db, approved.credential) == pending.node_id
    from app.services.nodes import rotate_node_credential

    replacement = rotate_node_credential(
        enrollment_db,
        node_id=pending.node_id,
        actor="bootstrap-admin",
        now=datetime(2026, 12, 29, 12, 2, tzinfo=timezone.utc),
    )
    assert replacement is not None
    assert replacement != approved.credential
    assert authenticate_node_credential(enrollment_db, approved.credential) is None
    assert authenticate_node_credential(enrollment_db, replacement) == pending.node_id
    from app.services.nodes import list_node_credentials, revoke_node_credential

    credential_inventory = list_node_credentials(enrollment_db, node_id=pending.node_id)
    assert credential_inventory is not None
    assert len(credential_inventory) == 2
    assert all("credential_digest" not in item for item in credential_inventory)
    replacement_record = next(
        item for item in credential_inventory
        if item["active"] and item["credential_id"]
    )
    assert revoke_node_credential(
        enrollment_db,
        node_id=pending.node_id,
        credential_id=__import__("uuid").UUID(replacement_record["credential_id"]),
        actor="bootstrap-admin",
        now=datetime(2026, 12, 29, 12, 3, tzinfo=timezone.utc),
    )
    assert authenticate_node_credential(enrollment_db, replacement) is None
    assert not revoke_node_credential(
        enrollment_db,
        node_id=pending.node_id,
        credential_id=__import__("uuid").UUID(replacement_record["credential_id"]),
        actor="bootstrap-admin",
        now=datetime(2026, 12, 29, 12, 4, tzinfo=timezone.utc),
    )
    replacement_digest = hashlib.sha256(replacement.encode("ascii")).hexdigest()
    assert enrollment_db.execute(
        "SELECT count(*) FROM node_credentials WHERE node_id = %s AND credential_digest = %s",
        (pending.node_id, replacement_digest),
    ).fetchone() == (1,)
    assert enrollment_db.execute(
        "SELECT count(*) FROM security_audit_events WHERE subject_id = %s AND event_type = 'NODE.CREDENTIAL.ROTATED'",
        (pending.node_id,),
    ).fetchone() == (1,)
    assert authenticate_node_credential(enrollment_db, "wrong-token") is None
    assert enrollment_db.execute("SELECT state FROM nodes WHERE id = %s", (pending.node_id,)).fetchone() == ("active",)
    assert enrollment_db.execute("SELECT count(*) FROM node_scopes WHERE node_id = %s", (pending.node_id,)).fetchone() == (2,)
    from app.services.nodes import heartbeat_node, get_node_self

    heartbeat = heartbeat_node(
        enrollment_db,
        node_id=pending.node_id,
        firmware_version="0.2.0",
        transport="wifi",
        now=datetime(2026, 12, 29, 12, 1, tzinfo=timezone.utc),
    )
    assert heartbeat is not None
    assert heartbeat["firmware_version"] == "0.2.0"
    assert heartbeat["transport"] == "wifi"
    assert heartbeat["last_seen_at"] == datetime(2026, 12, 29, 12, 1, tzinfo=timezone.utc)
    own_profile = get_node_self(enrollment_db, node_id=pending.node_id)
    assert own_profile is not None
    assert own_profile["node_id"] == str(pending.node_id)
    assert own_profile["state"] == "active"
    assert enrollment_db.execute(
        "SELECT count(*) FROM security_audit_events WHERE subject_id = %s AND event_type = 'NODE.APPROVED'",
        (pending.node_id,),
    ).fetchone() == (1,)

    assert revoke_node(enrollment_db, node_id=pending.node_id, actor="bootstrap-admin")
    assert authenticate_node_credential(enrollment_db, approved.credential) is None
    assert enrollment_db.execute("SELECT state FROM nodes WHERE id = %s", (pending.node_id,)).fetchone() == ("revoked",)
    assert enrollment_db.execute(
        "SELECT revoked_at IS NOT NULL FROM node_credentials WHERE node_id = %s",
        (pending.node_id,),
    ).fetchone() == (True,)
    assert not revoke_node(enrollment_db, node_id=pending.node_id, actor="bootstrap-admin")


def test_approval_rejects_unknown_scope_without_writes(enrollment_db):
    from app.services.nodes import approve_node

    now = datetime(2026, 12, 29, 12, 0, tzinfo=timezone.utc)
    invitation = issue_invitation(enrollment_db, created_by="integration-test", lifetime_minutes=60, now=now)
    # A valid enrollment is required to create the pending node.
    private, public = _keypair()
    issued = issue_device_challenge(enrollment_db, invitation_token=invitation.token, public_key=public, now=now)
    raw_challenge = base64.urlsafe_b64decode(issued.challenge + "=" * (-len(issued.challenge) % 4))
    signature = private.sign(enrollment_signed_message(raw_challenge, invitation.token))
    pending = complete_device_enrollment(
        enrollment_db,
        invitation_token=invitation.token,
        challenge=issued.challenge,
        signature=_encoded(signature),
        hardware_profile_id="esp32-s3-generic",
        transport="wifi",
        now=now,
    )
    with pytest.raises(ValueError, match="not allowed"):
        approve_node(enrollment_db, node_id=pending.node_id, actor="admin", scopes=["admin:*"])
    assert enrollment_db.execute("SELECT state FROM nodes WHERE id = %s", (pending.node_id,)).fetchone() == ("pending_approval",)
    assert enrollment_db.execute("SELECT count(*) FROM node_credentials").fetchone() == (0,)
