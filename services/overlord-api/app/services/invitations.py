"""Database-backed invitation issuance and revocation."""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

from app.security.invitations import generate_invitation_token, hash_invitation_token


@dataclass(frozen=True)
class IssuedInvitation:
    invitation_id: UUID
    token: str
    expires_at: datetime


def issue_invitation(
    connection: Any,
    *,
    created_by: str,
    lifetime_minutes: int,
    now: datetime | None = None,
) -> IssuedInvitation:
    """Create a single-use invitation and return its raw token exactly once."""
    if not 1 <= lifetime_minutes <= 10080:
        raise ValueError("lifetime_minutes must be between 1 and 10080")
    if not created_by or len(created_by) > 200:
        raise ValueError("created_by must contain 1 to 200 characters")
    created_at = now or datetime.now(timezone.utc)
    if created_at.tzinfo is None or created_at.utcoffset() is None:
        raise ValueError("now must be timezone-aware")

    token = generate_invitation_token()
    expires_at = created_at + timedelta(minutes=lifetime_minutes)
    with connection.transaction():
        with connection.cursor() as cursor:
            cursor.execute(
                """INSERT INTO node_invitations
                   (token_digest, created_by, created_at, expires_at)
                   VALUES (%s, %s, %s, %s) RETURNING id""",
                (hash_invitation_token(token), created_by, created_at, expires_at),
            )
            row = cursor.fetchone()
            if row is None:
                raise RuntimeError("Invitation insert did not return an identifier")
            invitation_id = row[0]
            cursor.execute(
                """INSERT INTO security_audit_events
                   (actor, event_type, subject_id, metadata)
                   VALUES (%s, %s, %s, %s::jsonb)""",
                (created_by, "INVITATION.CREATED", invitation_id, '{"max_uses":1}'),
            )
    return IssuedInvitation(invitation_id, token, expires_at)


def revoke_invitation(connection: Any, *, invitation_id: UUID, actor: str) -> bool:
    """Revoke an unused invitation and audit the change atomically."""
    if not actor or len(actor) > 200:
        raise ValueError("actor must contain 1 to 200 characters")
    with connection.transaction():
        with connection.cursor() as cursor:
            cursor.execute(
                """UPDATE node_invitations SET revoked_at = now()
                   WHERE id = %s AND consumed_at IS NULL AND revoked_at IS NULL
                   RETURNING id""",
                (invitation_id,),
            )
            row = cursor.fetchone()
            if row is None:
                return False
            cursor.execute(
                """INSERT INTO security_audit_events
                   (actor, event_type, subject_id, metadata)
                   VALUES (%s, %s, %s, %s::jsonb)""",
                (actor, "INVITATION.REVOKED", invitation_id, "{}"),
            )
    return True
