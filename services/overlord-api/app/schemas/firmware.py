"""Firmware release publication and signed manifest contracts."""
from typing import Annotated

from pydantic import AnyHttpUrl, BaseModel, ConfigDict, Field, field_validator

FirmwareVersion = Annotated[
    str,
    Field(pattern=r"^[0-9]+\.[0-9]+\.[0-9]+(?:[-+][A-Za-z0-9.-]+)?$", max_length=80),
]
Sha256 = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]


class FirmwareReleasePublishRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    board_profile_id: str = Field(min_length=1, max_length=100)
    firmware_version: FirmwareVersion
    chip_target: str = Field(min_length=1, max_length=40)
    artifact_url: AnyHttpUrl
    artifact_sha256: Sha256
    artifact_size_bytes: int = Field(gt=0, le=2**31 - 1)
    partition_layout_id: str = Field(min_length=1, max_length=120)
    min_bootloader_version: str | None = Field(default=None, max_length=80)
    abi: str = Field(min_length=1, max_length=100)

    @field_validator("artifact_url")
    @classmethod
    def require_https_without_credentials(cls, value: AnyHttpUrl) -> AnyHttpUrl:
        if value.scheme != "https" or value.username is not None or value.password is not None:
            raise ValueError("artifact_url must be HTTPS and must not contain credentials")
        return value


class FirmwareManifestResponse(BaseModel):
    manifest: dict[str, object]
    signature: str
    signing_key_id: str


class FirmwareSigningKeyResponse(BaseModel):
    signing_key_id: str
    algorithm: str = "Ed25519"
    public_key_b64: str
