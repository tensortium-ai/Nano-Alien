import os
from datetime import datetime, timezone
from typing import Literal
from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException, status
from pydantic import BaseModel, Field

from app.db import database_connection
from app.schemas.invitations import (
    InvitationCreateRequest,
    InvitationCreatedResponse,
    InvitationRevokedResponse,
)
from app.security.admin import require_admin
from app.services.invitations import issue_invitation, revoke_invitation

app = FastAPI(
    title="Nano Alien Overlord API",
    version="0.1.0",
    summary="Control-plane API for the Nano Alien Hive.",
)


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    service: str = "nano-alien-overlord"


class OverlordStatus(BaseModel):
    role: Literal["OVERLORD"] = "OVERLORD"
    status: Literal["starting", "ready", "degraded"] = "starting"
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


@app.get("/healthz", response_model=HealthResponse, tags=["operations"])
async def healthz() -> HealthResponse:
    """Liveness probe; does not imply that external dependencies are ready."""
    return HealthResponse()


@app.get("/v1/overlord/status", response_model=OverlordStatus, tags=["overlord"])
async def overlord_status() -> OverlordStatus:
    """Return basic process status. Dependency-aware readiness will be added with DB/MQTT."""
    return OverlordStatus(status="starting")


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
