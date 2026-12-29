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
