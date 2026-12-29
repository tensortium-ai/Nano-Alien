"""Transport contracts for proof-of-possession device enrollment."""
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from typing_extensions import Annotated


Token = Annotated[str, StringConstraints(min_length=32, max_length=512)]
PublicKey = Annotated[str, StringConstraints(min_length=43, max_length=44)]
Challenge = Annotated[str, StringConstraints(min_length=43, max_length=43)]
Signature = Annotated[str, StringConstraints(min_length=86, max_length=88)]
HardwareProfile = Annotated[str, StringConstraints(min_length=1, max_length=100)]
FirmwareVersion = Annotated[str, StringConstraints(min_length=1, max_length=80)]


class EnrollmentChallengeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    invitation_token: Token
    public_key: PublicKey


class EnrollmentChallengeResponse(BaseModel):
    challenge_id: UUID
    challenge: str
    expires_at: str


class EnrollmentCompleteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    invitation_token: Token
    challenge: Challenge
    signature: Signature
    hardware_profile_id: HardwareProfile
    transport: Literal["wifi", "ble", "ethernet", "usb"]
    firmware_version: FirmwareVersion | None = Field(default=None)


class EnrollmentPendingResponse(BaseModel):
    node_id: UUID
    state: Literal["pending_approval"] = "pending_approval"
    submitted_at: str
