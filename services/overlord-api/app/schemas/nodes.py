"""Administrator node lifecycle API contracts."""
from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Scope = Annotated[str, StringConstraints(min_length=1, max_length=80)]
DEFAULT_NODE_SCOPES = ("node:heartbeat", "node:read:self")
ALLOWED_NODE_SCOPES = frozenset(DEFAULT_NODE_SCOPES)


class NodeApprovalRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scopes: list[Scope] = Field(default_factory=lambda: list(DEFAULT_NODE_SCOPES), min_length=1, max_length=8)


class NodeApprovalResponse(BaseModel):
    node_id: UUID
    state: str
    credential: str
    scopes: list[str]
    approved_at: datetime


class NodeRevokedResponse(BaseModel):
    node_id: UUID
    revoked: bool



class NodeCredentialRotatedResponse(BaseModel):
    node_id: UUID
    credential: str
    rotated_at: datetime
