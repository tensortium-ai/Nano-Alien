from datetime import datetime, timezone
from typing import Literal

from fastapi import FastAPI
from pydantic import BaseModel, Field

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
