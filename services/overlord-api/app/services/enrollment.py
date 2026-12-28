"""Transactional device enrollment primitives.

The caller must supply a psycopg-compatible connection. Authentication of the
invitation issuer, device proof-of-possession, and administrator approval are
separate gates and are intentionally not bypassed by this function.
"""
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from app.security.invitations import hash_invitation_token


class EnrollmentRejected(Exception):
    """Raised when an invitation cannot be consumed; message is non-specific."""


@dataclass(frozen=True)
class PendingEnrollment:
    node_id: UUID
    submitted_at: datetime


def consume_invitation(
    connection: Any,
    *,
    invitation_token: str,
    hardware_profile_id: str,
    transport: str,
    firmware_version: str | None = None,
    now: datetime | None = None,
) -> PendingEnrollment:
    """Atomically consume one invitation, create a pending node, and audit it.

    A row lock serializes competing enrollment attempts. All writes share one
    database transaction, so an audit or node insert failure rolls back token
    consumption as well. Raw invitation tokens are never persisted or logged.
    """
    try:
        token_digest = hash_invitation_token(invitation_token)
    except ValueError as exc:
        raise EnrollmentRejected("Invitation is invalid or unavailable") from exc

    submitted_at = now or datetime.now(timezone.utc)
    if submitted_at.tzinfo is None or submitted_at.utcoffset() is None:
        raise ValueError("now must be timezone-aware")

    with connection.transaction():
        with connection.cursor() as cursor:
            cursor.execute(
                """SELECT id, expires_at, consumed_at, revoked_at
                   FROM node_invitations WHERE token_digest = %s FOR UPDATE""",
                (token_digest,),
            )
            invitation = cursor.fetchone()
            if invitation is None:
                raise EnrollmentRejected("Invitation is invalid or unavailable")

            invitation_id, expires_at, consumed_at, revoked_at = invitation
            if (
                consumed_at is not None
                or revoked_at is not None
                or expires_at <= submitted_at
            ):
                raise EnrollmentRejected("Invitation is invalid or unavailable")

            cursor.execute(
                """INSERT INTO nodes
                   (hardware_profile_id, transport, firmware_version, state)
                   VALUES (%s, %s, %s, 'pending_approval') RETURNING id""",
                (hardware_profile_id, transport, firmware_version),
            )
            node_row = cursor.fetchone()
            if node_row is None:
                raise RuntimeError("Node insert did not return an identifier")
            node_id = node_row[0]

            cursor.execute(
                """UPDATE node_invitations SET consumed_at = %s
                   WHERE id = %s AND consumed_at IS NULL AND revoked_at IS NULL
                     AND expires_at > %s RETURNING id""",
                (submitted_at, invitation_id, submitted_at),
            )
            if cursor.fetchone() is None:
                raise EnrollmentRejected("Invitation is invalid or unavailable")

            cursor.execute(
                """INSERT INTO security_audit_events
                   (actor, event_type, subject_id, metadata)
                   VALUES (%s, %s, %s, %s::jsonb)""",
                (
                    "device-enrollment",
                    "NODE.ENROLLMENT_PENDING",
                    node_id,
                    '{"state":"pending_approval"}',
                ),
            )

    return PendingEnrollment(node_id=node_id, submitted_at=submitted_at)
