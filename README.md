# Nano Alien

[![Overlord API CI](https://github.com/tensortium-ai/Nano-Alien/actions/workflows/overlord-api.yml/badge.svg?branch=main)](https://github.com/tensortium-ai/Nano-Alien/actions/workflows/overlord-api.yml)

**Nano Alien is a modular edge-to-cloud platform connecting ESP32-family devices, Linux-hosted Overlords, and optional GPU/cloud workers.**

It coordinates edge devices through shared identity, policy, scheduling, memory, and update systems. The project is under active development; it is not yet production-ready.

## Project at a glance

| Role | Platform | Responsibility |
|---|---|---|
| **OVERLORD** | Linux server / companion | Control plane, identity, policy, scheduling, memory, web |
| **DRONE** | ESP32-family MCU | Edge device running ESP-IDF and FreeRTOS |
| **ASCENSION** | GPU / cloud worker | Higher-compute workloads |

Core layers: **Identity · Mesh · Brain · Scheduler · Memory · Evolution**

## Goals

- Unified responsive website with public documentation and authenticated operations.
- Android-friendly installable PWA first; native app later.
- Secure device enrollment with invitations, cryptographic proof, and administrator approval.
- USB browser flasher, signed firmware releases, and autonomous OTA.
- Explicit board profiles; ESP32 variants are not assumed interchangeable.
- Hybrid Hive authority: central identity/global policy with bounded local autonomy.
- Single Linux-hosted Overlord first, with a migration path to private infrastructure.

## Architecture

The initial system is a **modular monolith**, not microservices.

- API: FastAPI
- Data: PostgreSQL (pgvector planned for vector memory)
- Messaging: MQTT and Redis Streams infrastructure
- Web: React, TypeScript, responsive PWA
- Firmware: ESP-IDF, FreeRTOS, C/C++
- Deployment: Docker Compose

See [architecture overview](docs/architecture/overview.md), [hardware profiles](docs/architecture/hardware-profiles.md), and the [DRONE firmware runtime](docs/firmware/drone-runtime.md).

## Current implementation

Implemented: Overlord API foundation, PostgreSQL migrations, invitation-backed enrollment, Ed25519 proof-of-possession, administrator node approval/revocation, scoped device credentials, heartbeat and self-profile endpoints, credential rotation, generic ESP32-family hardware profiles, signed firmware manifest publication/retrieval, and automated API tests.

The first ESP-IDF DRONE runtime now boots safely, reports silicon/security state, and is built in CI for ESP32, ESP32-S2, ESP32-S3, ESP32-C3, and ESP32-C6. It intentionally remains offline and does not enroll or flash updates yet.

Still in development: website/PWA, exact carrier-board profiles, authenticated network provisioning/enrollment, device-side manifest verification, production ESP-IDF artifact publishing, USB flashing, full OTA workflow, and production deployment hardening. Do not treat this repository as a production-ready device-management service.

## Getting started

Requirements: Docker Engine and Docker Compose plugin. Python 3.12+ is needed to run API tests locally.

1. Clone the repository.
2. Copy `.env.example` to `.env`.
3. Replace development values with locally generated secrets. Never reuse production credentials.
4. Start the stack:

```bash
docker compose up --build
```

5. Check [http://localhost:8000/healthz](http://localhost:8000/healthz).

See [Local Compose deployment](docs/deployment/local-compose.md) for details and deployment boundaries.

### Run API tests

```bash
cd services/overlord-api
python -m pip install -e '.[dev]'
pytest
```

PostgreSQL integration tests require a disposable test database; see the CI workflow and test configuration.

## Security model

- Discovery is not authentication.
- Enrollment requires a high-entropy, single-use invitation and cryptographic proof-of-possession.
- New devices remain pending until administrator approval.
- Device credentials are separate from invitations, stored as digests, scoped, rotatable, and revocable.
- Rate limits and security audit events protect sensitive operations.
- Local safety rules continue to apply during network outages.
- Never commit passwords, API tokens, private keys, production certificates, signing keys, or user data.

Read [SECURITY.md](SECURITY.md) before reporting a vulnerability.

## Hardware and firmware

Board profiles declare the actual chip target, flash and partition layout, interfaces, radio support, pin/power constraints, and ABI. Generic ESP32-family profiles are conservative and do not imply every board exposes every peripheral.

Firmware releases must come from reproducible ESP-IDF builds. The Overlord now publishes Ed25519-signed release manifests binding artifacts to hashes and compatible board profiles; see [signed firmware releases](docs/firmware/signed-releases.md). Configure the signing seed only as a runtime secret. The API does not build or host firmware binaries. OTA should support staged rollout, health checks, and rollback. The browser flasher must validate chip and image compatibility and require explicit confirmation.

**No placeholder firmware binaries, guessed flash offsets, or fabricated release signatures belong in a release.**

## Repository map

- `services/overlord-api/` — API, services, schemas, migrations, tests
- `apps/web/` — planned website and PWA
- `firmware/esp-idf/` — ESP32-family DRONE firmware project
- `hardware/boards/` — board profile assets
- `docs/` — architecture, operations, flashing, OTA, troubleshooting
- `deploy/` — Linux deployment assets
- `.github/` — CI and contribution workflows

## Contributing

Bug reports, documentation improvements, tests, and implementation contributions are welcome. Read [CONTRIBUTING.md](CONTRIBUTING.md) before opening an issue or pull request. Report vulnerabilities privately as described in [SECURITY.md](SECURITY.md).

## Project status

Nano Alien is under active development. Work is tracked in GitHub issues and pull requests. Implementation proceeds on feature branches and is reviewed before integration into the default branch.

## License

**All rights reserved.** Copyright © 2026 Nano Alien. No license is granted to use, copy, modify, publish, distribute, sublicense, or create derivative works from this software or its documentation, except where applicable law independently permits such activity. All rights are reserved by the copyright holder. GitHub visibility does not grant permission to reuse this code.
