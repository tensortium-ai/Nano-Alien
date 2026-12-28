from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class InvitationCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    lifetime_minutes: int = Field(default=60, ge=1, le=10080)


class InvitationCreatedResponse(BaseModel):
    invitation_id: UUID
    invitation_token: str
    expires_at: datetime
    max_uses: int = 1


class InvitationRevokedResponse(BaseModel):
    invitation_id: UUID
    revoked: bool
