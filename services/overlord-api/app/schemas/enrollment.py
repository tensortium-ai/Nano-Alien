"""API contracts for device enrollment; these are not persistence models."""
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class EnrollmentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    invitation_token: str = Field(min_length=32, max_length=512)
    hardware_profile_id: str = Field(min_length=1, max_length=100)
    firmware_version: str | None = Field(default=None, max_length=100)
    transport: Literal["ble", "wifi", "ethernet", "usb"]


class EnrollmentPendingResponse(BaseModel):
    node_id: UUID
    state: Literal["pending_approval"] = "pending_approval"
    submitted_at: datetime


class NodeApprovalRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    assigned_scopes: list[str] = Field(min_length=1, max_length=32)


class NodeSummary(BaseModel):
    node_id: UUID
    state: Literal["pending_approval", "active", "offline", "revoked"]
    hardware_profile_id: str
    created_at: datetime
    last_seen_at: datetime | None = None
