import base64
import binascii
from datetime import datetime, timezone
from typing import Literal
from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException, Request, status
from pydantic import BaseModel, Field

from app.db import database_connection
from app.firmware_api import router as firmware_router
from app.hardware.profiles import get_board_profile, list_board_profiles
from app.schemas.device_enrollment import (
    EnrollmentChallengeRequest,
    EnrollmentChallengeResponse,
    EnrollmentCompleteRequest,
    EnrollmentPendingResponse,
)
from app.schemas.invitations import (
    InvitationCreateRequest,
    InvitationCreatedResponse,
    InvitationRevokedResponse,
)
from app.security.admin import require_admin
from app.services.device_challenges import (
    issue_device_challenge,
    complete_device_enrollment,
)
from app.services.enrollment import EnrollmentRejected
from app.services.invitations import issue_invitation, revoke_invitation
from app.services.nodes import approve_node, list_nodes, get_node, revoke_node, authenticate_node_credential, heartbeat_node, get_node_self, rotate_node_credential, list_node_credentials, revoke_node_credential
from app.schemas.nodes import NodeApprovalRequest, NodeApprovalResponse, NodeRevokedResponse, NodeCredentialRotatedResponse
from app.schemas.node_runtime import NodeHeartbeatRequest
from app.services.request_limits import (
    RequestLimitExceeded,
    consume_request_budget,
)

app = FastAPI(
    title="Nano Alien Overlord API",
    version="0.1.0",
    summary="Control-plane API for the Nano Alien Hive.",
)
app.include_router(firmware_router)


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    service: str = "nano-alien-overlord"


class OverlordStatus(BaseModel):
    role: Literal["OVERLORD"] = "OVERLORD"
    status: Literal["starting", "ready", "degraded"] = "starting"
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


def _client_address(request: Request) -> str:
    # Do not trust X-Forwarded-For until explicit trusted-proxy support exists.
    if request.client is None or not request.client.host:
        raise HTTPException(status_code=503, detail="Enrollment service unavailable")
    return request.client.host


def _consume_enrollment_budget(
    connection,
    *,
    request: Request,
    route: str,
    limit: int,
) -> None:
    try:
        consume_request_budget(
            connection,
            client_address=_client_address(request),
            route=route,
            limit=limit,
            window_seconds=900,
        )
    except RequestLimitExceeded as exc:
        raise HTTPException(status_code=429, detail="Enrollment request limit exceeded") from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail="Enrollment service unavailable") from exc



def require_node(request: Request, connection=Depends(database_connection)) -> UUID:
    """Authenticate an approved node using its bearer credential."""
    scheme, _, token = request.headers.get("authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise HTTPException(status_code=401, detail="Invalid node credentials",
                            headers={"WWW-Authenticate": "Bearer"})
    node_id = authenticate_node_credential(connection, token)
    if node_id is None:
        raise HTTPException(status_code=401, detail="Invalid node credentials",
                            headers={"WWW-Authenticate": "Bearer"})
    return node_id


@app.get("/healthz", response_model=HealthResponse, tags=["operations"])
async def healthz() -> HealthResponse:
    """Liveness probe; does not imply that external dependencies are ready."""
    return HealthResponse()


def _database_schema_ready(connection) -> bool:
    """Return true only after the migration ledger exists in the configured database."""
    row = connection.execute(
        "SELECT to_regclass('public.schema_migrations') IS NOT NULL"
    ).fetchone()
    return bool(row and row[0])


@app.get("/readyz", tags=["operations"])
def readyz(connection=Depends(database_connection)) -> dict[str, str]:
    """Readiness probe; requires a reachable database with the schema initialized."""
    if not _database_schema_ready(connection):
        raise HTTPException(status_code=503, detail="Database schema is not ready")
    return {"status": "ready"}


@app.get("/v1/overlord/status", response_model=OverlordStatus, tags=["overlord"])
def overlord_status(connection=Depends(database_connection)) -> OverlordStatus:
    """Report readiness based on database connectivity and migration initialization."""
    ready = _database_schema_ready(connection)
    return OverlordStatus(status="ready" if ready else "degraded")


@app.post(
    "/v1/invitations",
    response_model=InvitationCreatedResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["enrollment"],
)
def create_invitation(
    request: InvitationCreateRequest,
    actor: str = Depends(require_admin),
    connection=Depends(database_connection),
) -> InvitationCreatedResponse:
    """Issue a one-use invitation. The raw token is returned only in this response."""
    issued = issue_invitation(
        connection,
        created_by=actor,
        lifetime_minutes=request.lifetime_minutes,
    )
    return InvitationCreatedResponse(
        invitation_id=issued.invitation_id,
        invitation_token=issued.token,
        expires_at=issued.expires_at,
    )


@app.post(
    "/v1/invitations/{invitation_id}/revoke",
    response_model=InvitationRevokedResponse,
    tags=["enrollment"],
)
def revoke_invitation_endpoint(
    invitation_id: UUID,
    actor: str = Depends(require_admin),
    connection=Depends(database_connection),
) -> InvitationRevokedResponse:
    revoked = revoke_invitation(connection, invitation_id=invitation_id, actor=actor)
    if not revoked:
        raise HTTPException(status_code=404, detail="Invitation not found or no longer revocable")
    return InvitationRevokedResponse(invitation_id=invitation_id, revoked=True)


@app.get("/v1/hardware/boards", tags=["hardware"])
async def list_hardware_board_profiles() -> dict[str, list[dict[str, object]]]:
    """List supported silicon-family profiles; exact board wiring remains explicit."""
    return {"profiles": [profile.public_dict() for profile in list_board_profiles()]}


@app.post(
    "/v1/nodes/enrollment/challenge",
    response_model=EnrollmentChallengeResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["device enrollment"],
)
def create_device_enrollment_challenge(
    body: EnrollmentChallengeRequest,
    request: Request,
    connection=Depends(database_connection),
) -> EnrollmentChallengeResponse:
    """Issue a short-lived challenge bound to the invitation and device public key."""
    _consume_enrollment_budget(
        connection, request=request, route="challenge", limit=10
    )
    try:
        encoded = body.public_key + "=" * (-len(body.public_key) % 4)
        public_key = base64.b64decode(encoded, altchars=b"-_", validate=True)
        if len(public_key) != 32:
            raise ValueError("wrong public key length")
        issued = issue_device_challenge(
            connection,
            invitation_token=body.invitation_token,
            public_key=public_key,
        )
    except (ValueError, binascii.Error, EnrollmentRejected) as exc:
        raise HTTPException(status_code=400, detail="Invitation or enrollment proof is invalid") from exc
    return EnrollmentChallengeResponse(
        challenge_id=issued.challenge_id,
        challenge=issued.challenge,
        expires_at=issued.expires_at.isoformat(),
    )


@app.post(
    "/v1/nodes/enrollment/complete",
    response_model=EnrollmentPendingResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["device enrollment"],
)
def complete_device_enrollment_endpoint(
    body: EnrollmentCompleteRequest,
    request: Request,
    connection=Depends(database_connection),
) -> EnrollmentPendingResponse:
    """Verify device proof and create a node awaiting administrator approval."""
    _consume_enrollment_budget(
        connection, request=request, route="complete", limit=20
    )
    if get_board_profile(body.hardware_profile_id) is None:
        raise HTTPException(status_code=400, detail="Unsupported hardware profile")
    try:
        pending = complete_device_enrollment(
            connection,
            invitation_token=body.invitation_token,
            challenge=body.challenge,
            signature=body.signature,
            hardware_profile_id=body.hardware_profile_id,
            transport=body.transport,
            firmware_version=body.firmware_version,
        )
    except EnrollmentRejected as exc:
        raise HTTPException(status_code=400, detail="Invitation or enrollment proof is invalid") from exc
    return EnrollmentPendingResponse(
        node_id=pending.node_id,
        submitted_at=pending.submitted_at.isoformat(),
    )


@app.get("/v1/nodes", tags=["nodes"])
def list_enrolled_nodes(actor: str = Depends(require_admin), connection=Depends(database_connection)) -> dict[str, list[dict[str, object]]]:
    """List enrolled nodes for administrators."""
    return {"nodes": list_nodes(connection)}


@app.get("/v1/nodes/{node_id}", tags=["nodes"])
def get_enrolled_node(node_id: UUID, actor: str = Depends(require_admin), connection=Depends(database_connection)) -> dict[str, object]:
    """Return one node and its granted scopes."""
    node = get_node(connection, node_id=node_id)
    if node is None:
        raise HTTPException(status_code=404, detail="Node not found")
    return node


@app.post("/v1/nodes/{node_id}/approve", response_model=NodeApprovalResponse, tags=["nodes"])
def approve_enrolled_node(node_id: UUID, body: NodeApprovalRequest, actor: str = Depends(require_admin), connection=Depends(database_connection)) -> NodeApprovalResponse:
    """Approve a pending node and issue a one-time bearer credential."""
    try:
        approved = approve_node(connection, node_id=node_id, actor=actor, scopes=body.scopes)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if approved is None:
        raise HTTPException(status_code=409, detail="Node is not pending approval")
    return NodeApprovalResponse(node_id=approved.node_id, state="active", credential=approved.credential, scopes=list(approved.scopes), approved_at=approved.approved_at)


@app.post("/v1/nodes/{node_id}/revoke", response_model=NodeRevokedResponse, tags=["nodes"])
def revoke_enrolled_node(node_id: UUID, actor: str = Depends(require_admin), connection=Depends(database_connection)) -> NodeRevokedResponse:
    """Revoke a node and all its bearer credentials atomically."""
    if not revoke_node(connection, node_id=node_id, actor=actor):
        raise HTTPException(status_code=404, detail="Node not found or already revoked")
    return NodeRevokedResponse(node_id=node_id, revoked=True)


@app.post("/v1/nodes/self/heartbeat", tags=["nodes"])
def node_heartbeat(
    body: NodeHeartbeatRequest,
    node_id: UUID = Depends(require_node),
    connection=Depends(database_connection),
) -> dict[str, object]:
    """Record a heartbeat for the authenticated node."""
    result = heartbeat_node(
        connection, node_id=node_id,
        firmware_version=body.firmware_version, transport=body.transport,
    )
    if result is None:
        raise HTTPException(status_code=403, detail="Node does not have heartbeat permission")
    return result


@app.get("/v1/nodes/self/profile", tags=["nodes"])
def read_own_node(
    node_id: UUID = Depends(require_node),
    connection=Depends(database_connection),
) -> dict[str, object]:
    """Return only the authenticated node's own profile and granted scopes."""
    node = get_node_self(connection, node_id=node_id)
    if node is None:
        raise HTTPException(status_code=403, detail="Node does not have self-read permission")
    return node



@app.get("/v1/nodes/{node_id}/credentials", tags=["nodes"])
def list_enrolled_node_credentials(
    node_id: UUID,
    actor: str = Depends(require_admin),
    connection=Depends(database_connection),
) -> dict[str, list[dict[str, object]]]:
    """List credential lifecycle metadata without exposing credential secrets or digests."""
    credentials = list_node_credentials(connection, node_id=node_id)
    if credentials is None:
        raise HTTPException(status_code=404, detail="Node not found")
    return {"credentials": credentials}


@app.post("/v1/nodes/{node_id}/credentials/{credential_id}/revoke", tags=["nodes"])
def revoke_enrolled_node_credential(
    node_id: UUID,
    credential_id: UUID,
    actor: str = Depends(require_admin),
    connection=Depends(database_connection),
) -> dict[str, object]:
    """Revoke one credential while leaving other credentials for the node intact."""
    if not revoke_node_credential(
        connection, node_id=node_id, credential_id=credential_id, actor=actor
    ):
        raise HTTPException(status_code=404, detail="Credential not found or no longer revocable")
    return {"node_id": str(node_id), "credential_id": str(credential_id), "revoked": True}


@app.post(
    "/v1/nodes/{node_id}/credentials/rotate",
    response_model=NodeCredentialRotatedResponse,
    tags=["nodes"],
)
def rotate_enrolled_node_credential(
    node_id: UUID,
    actor: str = Depends(require_admin),
    connection=Depends(database_connection),
) -> NodeCredentialRotatedResponse:
    """Replace all current node credentials; disclose the new secret once."""
    credential = rotate_node_credential(connection, node_id=node_id, actor=actor)
    if credential is None:
        raise HTTPException(status_code=409, detail="Node is not active")
    return NodeCredentialRotatedResponse(
        node_id=node_id,
        credential=credential,
        rotated_at=datetime.now(timezone.utc),
    )
