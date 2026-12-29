"""Database-backed, single-use enrollment challenges and proof completion."""
import base64
import hashlib
import os
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

from app.security.invitations import hash_invitation_token
from app.security.proof_of_possession import verify_enrollment_proof
from app.services.enrollment import EnrollmentRejected, PendingEnrollment

CHALLENGE_TTL = timedelta(minutes=5)
CHALLENGE_ISSUANCE_WINDOW = timedelta(minutes=15)
MAX_CHALLENGES_PER_INVITATION = 5


@dataclass(frozen=True)
class IssuedChallenge:
    challenge_id: UUID
    challenge: str
    expires_at: datetime


def _decode_challenge(value: str) -> bytes:
    if not isinstance(value, str) or not value or len(value) > 64:
        raise EnrollmentRejected("Enrollment proof is invalid or unavailable")
    try:
        raw = base64.b64decode(
            value + "=" * (-len(value) % 4), altchars=b"-_", validate=True
        )
    except (ValueError, TypeError) as exc:
        raise EnrollmentRejected("Enrollment proof is invalid or unavailable") from exc
    if len(raw) != 32:
        raise EnrollmentRejected("Enrollment proof is invalid or unavailable")
    return raw


def _aware(value: datetime) -> None:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("timestamp must be timezone-aware")


def issue_device_challenge(
    connection: Any,
    *,
    invitation_token: str,
    public_key: bytes,
    now: datetime | None = None,
) -> IssuedChallenge:
    """Issue a five-minute challenge, storing only its digest and the public key."""
    if not isinstance(public_key, bytes) or len(public_key) != 32:
        raise ValueError("public_key must be exactly 32 raw Ed25519 bytes")
    try:
        invitation_digest = hash_invitation_token(invitation_token)
    except ValueError as exc:
        raise EnrollmentRejected("Invitation is invalid or unavailable") from exc
    created_at = now or datetime.now(timezone.utc)
    _aware(created_at)
    challenge = os.urandom(32)
    expires_at = created_at + CHALLENGE_TTL
    challenge_digest = hashlib.sha256(challenge).hexdigest()

    with connection.transaction():
        with connection.cursor() as cursor:
            cursor.execute(
                """SELECT id, expires_at, consumed_at, revoked_at
                   FROM node_invitations WHERE token_digest = %s FOR UPDATE""",
                (invitation_digest,),
            )
            invitation = cursor.fetchone()
            if invitation is None:
                raise EnrollmentRejected("Invitation is invalid or unavailable")
            invitation_id, invitation_expires, consumed_at, revoked_at = invitation
            if consumed_at is not None or revoked_at is not None or invitation_expires <= created_at:
                raise EnrollmentRejected("Invitation is invalid or unavailable")
            # The invitation row lock serializes concurrent issuance attempts.
            # This makes the per-invitation quota race-safe without a cache.
            cursor.execute(
                """SELECT count(*) FROM node_enrollment_challenges
                   WHERE invitation_id = %s AND created_at > %s""",
                (invitation_id, created_at - CHALLENGE_ISSUANCE_WINDOW),
            )
            count_row = cursor.fetchone()
            if count_row is None or count_row[0] >= MAX_CHALLENGES_PER_INVITATION:
                raise EnrollmentRejected("Invitation is invalid or unavailable")
            cursor.execute(
                """INSERT INTO node_enrollment_challenges
                   (challenge_digest, invitation_id, public_key, created_at, expires_at)
                   VALUES (%s, %s, %s, %s, %s) RETURNING id""",
                (challenge_digest, invitation_id, public_key, created_at, expires_at),
            )
            row = cursor.fetchone()
            if row is None:
                raise RuntimeError("Challenge insert did not return an identifier")
            challenge_id = row[0]

    encoded = base64.urlsafe_b64encode(challenge).decode("ascii").rstrip("=")
    return IssuedChallenge(challenge_id, encoded, expires_at)


def complete_device_enrollment(
    connection: Any,
    *,
    invitation_token: str,
    challenge: str,
    signature: str,
    hardware_profile_id: str,
    transport: str,
    firmware_version: str | None = None,
    now: datetime | None = None,
) -> PendingEnrollment:
    """Verify proof and atomically consume challenge + invitation + create node."""
    try:
        invitation_digest = hash_invitation_token(invitation_token)
    except ValueError as exc:
        raise EnrollmentRejected("Enrollment proof is invalid or unavailable") from exc
    challenge_bytes = _decode_challenge(challenge)
    challenge_digest = hashlib.sha256(challenge_bytes).hexdigest()
    submitted_at = now or datetime.now(timezone.utc)
    _aware(submitted_at)

    with connection.transaction():
        with connection.cursor() as cursor:
            # All enrollment paths lock invitation first, then challenge.
            cursor.execute(
                """SELECT id, expires_at, consumed_at, revoked_at
                   FROM node_invitations WHERE token_digest = %s FOR UPDATE""",
                (invitation_digest,),
            )
            invitation = cursor.fetchone()
            if invitation is None:
                raise EnrollmentRejected("Enrollment proof is invalid or unavailable")
            invitation_id, invitation_expires, invitation_consumed, invitation_revoked = invitation
            if (
                invitation_consumed is not None
                or invitation_revoked is not None
                or invitation_expires <= submitted_at
            ):
                raise EnrollmentRejected("Enrollment proof is invalid or unavailable")

            cursor.execute(
                """SELECT id, public_key, expires_at, consumed_at
                   FROM node_enrollment_challenges
                   WHERE challenge_digest = %s AND invitation_id = %s
                   FOR UPDATE""",
                (challenge_digest, invitation_id),
            )
            challenge_row = cursor.fetchone()
            if challenge_row is None:
                raise EnrollmentRejected("Enrollment proof is invalid or unavailable")
            challenge_id, public_key, challenge_expires, challenge_consumed = challenge_row
            if challenge_consumed is not None or challenge_expires <= submitted_at:
                raise EnrollmentRejected("Enrollment proof is invalid or unavailable")

            public_key_b64 = base64.urlsafe_b64encode(bytes(public_key)).decode("ascii").rstrip("=")
            try:
                fingerprint = verify_enrollment_proof(
                    public_key_b64=public_key_b64,
                    challenge_b64=challenge,
                    signature_b64=signature,
                    invitation_token=invitation_token,
                )
            except ValueError as exc:
                # Malformed proof encodings are ordinary enrollment rejection,
                # not an unhandled 500 from the public completion endpoint.
                raise EnrollmentRejected(
                    "Enrollment proof is invalid or unavailable"
                ) from exc
            if fingerprint is None:
                raise EnrollmentRejected("Enrollment proof is invalid or unavailable")

            cursor.execute(
                """INSERT INTO nodes
                   (hardware_profile_id, transport, firmware_version, credential_fingerprint, state)
                   VALUES (%s, %s, %s, %s, 'pending_approval') RETURNING id""",
                (hardware_profile_id, transport, firmware_version, fingerprint),
            )
            node_row = cursor.fetchone()
            if node_row is None:
                raise RuntimeError("Node insert did not return an identifier")
            node_id = node_row[0]

            cursor.execute(
                """UPDATE node_enrollment_challenges SET consumed_at = %s
                   WHERE id = %s AND consumed_at IS NULL AND expires_at > %s
                   RETURNING id""",
                (submitted_at, challenge_id, submitted_at),
            )
            if cursor.fetchone() is None:
                raise EnrollmentRejected("Enrollment proof is invalid or unavailable")
            cursor.execute(
                """UPDATE node_invitations SET consumed_at = %s
                   WHERE id = %s AND consumed_at IS NULL AND revoked_at IS NULL
                     AND expires_at > %s RETURNING id""",
                (submitted_at, invitation_id, submitted_at),
            )
            if cursor.fetchone() is None:
                raise EnrollmentRejected("Enrollment proof is invalid or unavailable")
            cursor.execute(
                """INSERT INTO security_audit_events
                   (actor, event_type, subject_id, metadata)
                   VALUES (%s, %s, %s, %s::jsonb)""",
                (
                    "device-enrollment",
                    "NODE.ENROLLMENT_PROOF_VERIFIED",
                    node_id,
                    '{"state":"pending_approval","proof":"ed25519"}',
                ),
            )

    return PendingEnrollment(node_id=node_id, submitted_at=submitted_at)
