"""HTTP routes for publishing and retrieving signed firmware metadata."""
from fastapi import APIRouter, Depends, HTTPException, status
from psycopg.errors import UniqueViolation

from app.db import database_connection
from app.schemas.firmware import (
    FirmwareManifestResponse,
    FirmwareReleasePublishRequest,
    FirmwareSigningKeyResponse,
)
from app.security.admin import require_admin
from app.services.firmware import (
    FirmwareSigningUnavailable,
    get_firmware_signing_public_key,
    get_latest_firmware_manifest,
    publish_firmware_release,
)

router = APIRouter(tags=["firmware"])


@router.post(
    "/v1/firmware/releases",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_admin)],
)
def create_firmware_release(
    body: FirmwareReleasePublishRequest,
    actor: str = Depends(require_admin),
    connection=Depends(database_connection),
) -> dict[str, object]:
    """Publish immutable, signed metadata for an already-built firmware artifact."""
    try:
        return publish_firmware_release(
            connection,
            release=body.model_dump(mode="json"),
            actor=actor,
        )
    except FirmwareSigningUnavailable as exc:
        raise HTTPException(status_code=503, detail="Firmware signing is unavailable") from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except UniqueViolation as exc:
        raise HTTPException(status_code=409, detail="A release already exists for this board and version") from exc


@router.get(
    "/v1/firmware/manifest/{board_profile_id}",
    response_model=FirmwareManifestResponse,
)
def read_latest_firmware_manifest(
    board_profile_id: str,
    connection=Depends(database_connection),
) -> dict[str, object]:
    """Return the newest published signed manifest for a supported board profile."""
    result = get_latest_firmware_manifest(connection, board_profile_id=board_profile_id)
    if result is None:
        raise HTTPException(status_code=404, detail="No firmware release found for this board profile")
    return result


@router.get(
    "/v1/firmware/keys",
    response_model=FirmwareSigningKeyResponse,
)
def read_firmware_signing_key() -> dict[str, str]:
    """Expose the active public verification key; never expose signing material."""
    try:
        return get_firmware_signing_public_key()
    except FirmwareSigningUnavailable as exc:
        raise HTTPException(status_code=503, detail="Firmware signing is unavailable") from exc
