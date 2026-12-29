"""Authenticated node runtime API contracts."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from typing_extensions import Annotated

FirmwareVersion = Annotated[str, StringConstraints(min_length=1, max_length=80)]


class NodeHeartbeatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    firmware_version: FirmwareVersion | None = Field(default=None)
    transport: Literal["ble", "wifi", "ethernet", "usb"] | None = None
