# Nano Alien

Nano Alien is a modular edge-to-cloud platform coordinating ESP32-family devices (Drones), Linux-hosted Overlords, and optional GPU/cloud Ascension workers.

## Goals
- Unified responsive website with public documentation and authenticated operations.
- USB web flasher, signed firmware downloads, and autonomous OTA.
- Secure device enrollment through invitations and administrator approval.
- Hybrid Hive authority: central identity/global policy with bounded local autonomy.
- Explicit per-board hardware profiles; no assumption that ESP32 variants are interchangeable.
- Android-installable PWA first; native app later.
- Single Linux-hosted Overlord first, with a planned migration path to private infrastructure.

## Architecture
| Role | Responsibility |
|---|---|
| OVERLORD | Linux control plane: API, identity, policy, scheduling, memory, web |
| DRONE | ESP32-family edge device using ESP-IDF and FreeRTOS |
| ASCENSION | Optional GPU/cloud worker for heavier workloads |

Core layers: Identity, Mesh, Brain, Scheduler, Memory, Evolution. Initial stack: FastAPI, PostgreSQL/pgvector, MQTT, Redis Streams, React/TypeScript PWA, ESP-IDF. Begin as a modular monolith.

## Security
Discovery is not authentication. Enrollment requires cryptographic proof, a valid high-entropy single-use expiring invitation, and administrator approval. Use per-device credentials, scopes, replay protection, leases, rotation, and revocation. Keep local safety rules active during network outages. Never commit secrets, private keys, production certificates, or user data.

## Firmware and hardware
Each board profile declares chip target, flash and partition layout, interfaces, radio support, pin/power constraints, and ABI. Firmware artifacts must come from reproducible ESP-IDF builds. Signed OTA manifests include hashes and compatibility checks, with staged rollout, health checks, and rollback. Never publish placeholder binaries or invented flash offsets.

## Repository map
- `services/overlord-api/` — Overlord API
- `apps/web/` — responsive website and PWA
- `firmware/esp-idf/` — ESP32-family firmware
- `hardware/boards/` — board profiles
- `docs/` — architecture, operations, flashing, OTA, troubleshooting
- `deploy/` — Linux deployment assets

License selection is pending project-owner decision.
