"""Transactional administrator-controlled node lifecycle and credentials."""
import hashlib
import secrets
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from app.schemas.nodes import ALLOWED_NODE_SCOPES


@dataclass(frozen=True)
class ApprovedNode:
    node_id: UUID
    credential: str
    scopes: tuple[str, ...]
    approved_at: datetime


def _actor(value: str) -> None:
    if not value or len(value) > 200:
        raise ValueError("actor must contain 1 to 200 characters")


def approve_node(connection: Any, *, node_id: UUID, actor: str, scopes: list[str] | tuple[str, ...], now: datetime | None = None) -> ApprovedNode | None:
    """Lock a pending node, grant allowlisted scopes, and issue a one-time secret."""
    _actor(actor)
    if not scopes or len(scopes) > 8 or len(set(scopes)) != len(scopes):
        raise ValueError("scopes must be a non-empty unique list of at most 8 values")
    if any(scope not in ALLOWED_NODE_SCOPES for scope in scopes):
        raise ValueError("one or more requested scopes are not allowed")
    approved_at = now or datetime.now(timezone.utc)
    if approved_at.tzinfo is None or approved_at.utcoffset() is None:
        raise ValueError("now must be timezone-aware")
    raw_credential = secrets.token_urlsafe(32)
    digest = hashlib.sha256(raw_credential.encode("ascii")).hexdigest()
    with connection.transaction():
        with connection.cursor() as cursor:
            cursor.execute("SELECT state FROM nodes WHERE id = %s FOR UPDATE", (node_id,))
            row = cursor.fetchone()
            if row is None or row[0] != "pending_approval":
                return None
            cursor.execute("INSERT INTO node_credentials (node_id, credential_digest, created_at) VALUES (%s, %s, %s)", (node_id, digest, approved_at))
            for scope in scopes:
                cursor.execute("INSERT INTO node_scopes (node_id, scope, granted_at, granted_by) VALUES (%s, %s, %s, %s)", (node_id, scope, approved_at, actor))
            cursor.execute("UPDATE nodes SET state = 'active', approved_at = %s WHERE id = %s AND state = 'pending_approval' RETURNING id", (approved_at, node_id))
            if cursor.fetchone() is None:
                raise RuntimeError("Node state changed during approval")
            cursor.execute("INSERT INTO security_audit_events (actor, event_type, subject_id, metadata) VALUES (%s, %s, %s, %s::jsonb)", (actor, "NODE.APPROVED", node_id, '{"credential":"issued","credential_storage":"sha256"}'))
    return ApprovedNode(node_id, raw_credential, tuple(scopes), approved_at)


def list_nodes(connection: Any) -> list[dict[str, object]]:
    with connection.cursor() as cursor:
        cursor.execute("""SELECT n.id, n.hardware_profile_id, n.state, n.transport, n.firmware_version, n.created_at, n.approved_at, n.last_seen_at, n.revoked_at, COALESCE(array_agg(DISTINCT s.scope) FILTER (WHERE s.scope IS NOT NULL), '{}') FROM nodes n LEFT JOIN node_scopes s ON s.node_id = n.id GROUP BY n.id ORDER BY n.created_at DESC, n.id""")
        rows = cursor.fetchall()
    return [{"node_id":str(r[0]),"hardware_profile_id":r[1],"state":r[2],"transport":r[3],"firmware_version":r[4],"created_at":r[5],"approved_at":r[6],"last_seen_at":r[7],"revoked_at":r[8],"scopes":list(r[9] or [])} for r in rows]


def get_node(connection: Any, *, node_id: UUID) -> dict[str, object] | None:
    with connection.cursor() as cursor:
        cursor.execute("""SELECT n.id, n.hardware_profile_id, n.state, n.transport, n.firmware_version, n.created_at, n.approved_at, n.last_seen_at, n.revoked_at, COALESCE(array_agg(DISTINCT s.scope) FILTER (WHERE s.scope IS NOT NULL), '{}') FROM nodes n LEFT JOIN node_scopes s ON s.node_id = n.id WHERE n.id = %s GROUP BY n.id""", (node_id,))
        r = cursor.fetchone()
    if r is None:
        return None
    return {"node_id":str(r[0]),"hardware_profile_id":r[1],"state":r[2],"transport":r[3],"firmware_version":r[4],"created_at":r[5],"approved_at":r[6],"last_seen_at":r[7],"revoked_at":r[8],"scopes":list(r[9] or [])}


def revoke_node(connection: Any, *, node_id: UUID, actor: str) -> bool:
    """Revoke a node and all issued credentials atomically."""
    _actor(actor)
    with connection.transaction():
        with connection.cursor() as cursor:
            cursor.execute("UPDATE nodes SET state = 'revoked', revoked_at = now() WHERE id = %s AND state <> 'revoked' RETURNING id", (node_id,))
            if cursor.fetchone() is None:
                return False
            cursor.execute("UPDATE node_credentials SET revoked_at = now() WHERE node_id = %s AND revoked_at IS NULL", (node_id,))
            cursor.execute("INSERT INTO security_audit_events (actor, event_type, subject_id, metadata) VALUES (%s, %s, %s, %s::jsonb)", (actor, "NODE.REVOKED", node_id, '{"credentials_revoked":true}'))
    return True


def authenticate_node_credential(connection: Any, token: str) -> UUID | None:
    """Validate a bearer token without persisting its raw value."""
    if not isinstance(token, str) or not token or len(token) > 256:
        return None
    digest = hashlib.sha256(token.encode("utf-8")).hexdigest()
    with connection.transaction():
        with connection.cursor() as cursor:
            cursor.execute("""SELECT c.node_id FROM node_credentials c JOIN nodes n ON n.id = c.node_id WHERE c.credential_digest = %s AND c.revoked_at IS NULL AND (c.expires_at IS NULL OR c.expires_at > now()) AND n.state = 'active' FOR UPDATE OF c""", (digest,))
            row = cursor.fetchone()
            if row is None:
                return None
            cursor.execute("UPDATE node_credentials SET last_used_at = now() WHERE credential_digest = %s", (digest,))
            return row[0]
