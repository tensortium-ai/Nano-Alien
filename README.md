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

The first ESP-IDF DRONE runtime now boots safely, reports silicon/security state and read-only detected SPI flash capacity, and is built in CI for ESP32, ESP32-S2, ESP32-S3, ESP32-C3, and ESP32-C6. Flash-capacity reporting was merged in PR #20; it performs no flash writes or erases. The runtime intentionally remains offline and does not enroll or flash updates yet.

The firmware source also contains a fail-closed encrypted-NVS identity-storage module, but its feature flag defaults off and the boot path does not invoke it. Exact board/partition provisioning and hardware security validation are still required. The TLS-validated HTTPS enrollment client has been merged ([PR #10](https://github.com/tensortium-ai/Nano-Alien/pull/10)). It is a building block, not yet an end-to-end provisioning or credential lifecycle.

Still in development: complete operator website/PWA, exact carrier-board profiles, authenticated network provisioning/enrollment, device-side manifest verification, signed firmware release publication, full OTA workflow, and production deployment hardening. The initial responsive web console and Web Serial flasher have merged (PR #16). A localhost-only unsigned development HEX loader has merged (PR #17); CI-generated sparse HEX development images are for bench testing and are not production-signed releases. The flasher and development image pipeline are implemented, but production signing, public artifact hosting, exact-board qualification, and physical recovery testing remain launch blockers. Do not treat this repository as a production-ready device-management service.

## Launch readiness and projected schedule

**Status as of 2 January 2027: pre-pilot development. No production or pilot launch date is committed.** The current repository contains the Overlord API foundation and firmware build scaffolding, not a complete deployable Hive.

### Projected delivery window

Planning baseline: **32–44 weeks from 30 December 2026**, targeting a controlled pilot between **11 August and 3 November 2027**. This assumes approximately **40 focused engineering hours per week in total**, access to at least one real target carrier board early in the work, and timely access to test hardware. It is an engineering estimate, not a commitment. Hardware procurement, silicon/board-specific security constraints, security findings, or scope changes can move the window.

The plan targets an **Android-installable web PWA and one qualified ESP32 carrier-board family** for the first controlled pilot. It does not include native iOS/Android applications, broad multi-board certification, or optional GPU/ASCENSION capacity in the launch critical path. Workstreams overlap where practical.

| Workstream | Indicative window | Exit criteria |
|---|---:|---|
| 1. Select and qualify the first carrier board | Weeks 0–4 | Exact manufacturer/model/revision, chip and flash configuration, partition layout, interfaces, pin/power limits, and security capabilities are documented and bench-verified. Replace generic-only assumptions with a reviewed exact board profile. |
| 2. Secure boot and persistent device identity | Weeks 3–12 | Secure Boot and flash-encryption configuration is validated for the chosen board; NVS key protection is implemented and tested; device keys are persisted securely with recovery/rotation behavior. No production eFuses are burned automatically. |
| 3. Device provisioning and authenticated enrollment | Weeks 8–16 | DRONE can be provisioned over a supported transport, authenticate the Overlord over TLS, complete invitation/challenge proof, remain pending until approval, receive scoped credentials, heartbeat, and handle revocation and network loss safely. |
| 4. Firmware supply chain, verification, and OTA | Weeks 12–24 | CI produces real, reproducible board-specific binaries; artifacts are retained and published; DRONE verifies signed release metadata and firmware compatibility; HTTPS OTA supports staged rollout, health confirmation, rollback, and anti-rollback policy where supported. |
| 5. Overlord web console and Android PWA | Weeks 10–24 (parallel) | Authenticated operator UI supports sign-in, invitations, approvals, node inventory/status, credential lifecycle, firmware rollout visibility, audit events, and responsive installable-PWA behavior. |
| 6. USB browser flasher and recovery path | Weeks 20–28 | Browser flasher identifies the chip/board, checks image and partition compatibility, requires explicit confirmation, and is tested on supported desktop browsers. Document browser/Android limitations and provide download or OTA alternatives. |
| 7. Integration, security, and operational hardening | Weeks 28–36 | Hardware-in-loop tests cover enrollment, reboot, credential rotation/revocation, offline behavior, interrupted updates, rollback, and recovery. Production deployment has TLS, managed secrets, least-privilege admin access, backups/restore tests, monitoring, logs, runbooks, and incident procedures. |
| 8. Controlled pilot and remediation | Weeks 32–44 | Pilot acceptance criteria pass on the qualified board; blocking security/reliability defects are closed; release artifacts, deployment instructions, support path, and rollback procedure are ready. |

### Launch-blocking work still outstanding

The following items must be completed and verified before the controlled pilot is called launch-ready:

- [ ] **Hardware qualification:** choose the exact first carrier board and revision; validate flash size, partition table, PSRAM/peripherals, radios, pinout, power limits, and recovery interface. Generic silicon-family profiles are not production board profiles.
- [ ] **Device key storage:** finish and validate the existing fail-closed encrypted-NVS identity-storage module for the qualified board; supply and verify the board-specific NVS key and identity partitions, Secure Boot/flash-encryption configuration, manufacturing/provisioning procedures, and hardware tests. See the [DRONE identity-storage qualification procedure](docs/security/drone-identity-storage-validation.md). The module is disabled by default and is not yet called by the boot or commissioning flow; its presence in source is not proof that the board is securely provisioned.
- [ ] **Provisioning and connectivity:** implement supported BLE/Wi-Fi provisioning, TLS server authentication, reconnect/backoff, secure credential delivery, and safe behavior during network outages.
- [ ] **Firmware enrollment integration:** integrate the merged [DRONE HTTPS enrollment client](https://github.com/tensortium-ai/Nano-Alien/pull/10) into a commissioning/provisioning caller and complete lifecycle handling. The client PR is a bounded HTTPS proof-of-possession building block only: it does not configure Wi-Fi/BLE, persist the pending node ID, deliver the post-approval bearer credential, or send heartbeats. Complete those handoffs with secure storage, retry/expiry handling, heartbeat, rotation, and revocation.
- [ ] **Firmware release pipeline:** build and retain actual ESP-IDF binaries for the qualified board/profile; bind each artifact to a hash, size, ABI, chip, and partition layout; publish signed release metadata from protected signing infrastructure.
- [ ] **On-device update trust:** implement signature and compatibility verification on DRONE, HTTPS OTA, staged rollout controls, health checks, rollback, and anti-rollback decisions appropriate to the chip.
- [ ] **USB flasher and recovery:** finish and validate the initial browser serial workflow, wire signed release publication and public artifact hosting, test chip/board detection and interrupted-write recovery on real boards, and document supported browsers, secure contexts, permissions, and non-Web-Serial alternatives. CI development HEX images are not yet production-signed releases.
- [ ] **Operator website/PWA:** complete the initial `apps/web/` application and connect operator workflows to the authenticated Overlord API; add sign-in, node inventory/approval, audit views, and Android PWA installability.
- [ ] **Hive runtime integration:** connect the currently provisioned MQTT/Redis infrastructure to node events, job dispatch/status, and bounded local autonomy; verify that local safety policy continues when disconnected.
- [ ] **Production access control:** move beyond the current bootstrap admin bearer-token model to managed operator identities, role/scope authorization, secure secret rotation, and auditable administrative actions.
- [ ] **Production operations:** deploy the Linux Overlord with TLS, hardened configuration, database backup/restore, monitoring/alerting, log retention, migrations/rollback procedures, and documented incident response.
- [ ] **Release assurance:** complete automated API/firmware tests, hardware-in-loop and failure-injection tests, dependency/security review, installation documentation, and a pilot acceptance run.

### Explicitly deferred beyond the first pilot

Unless pilot requirements change, these are not prerequisites for the first controlled release: native mobile applications, certification of every ESP32 carrier board, optional ASCENSION/GPU workers, advanced vector-memory/pgvector features, and fully distributed multi-Overlord scheduling. They remain roadmap work, not silently assumed completed features.

**Launch rule:** do not mark a capability complete because its API shape, design document, or CI compile exists. Each launch-blocking item needs an implemented path, automated coverage where practical, and validation on the qualified hardware or deployment environment. Secure Boot/flash-encryption and NVS key-protection configuration must be validated against the exact target and the relevant ESP-IDF guidance before production provisioning.

## Getting started

Requirements: Docker Engine and Docker Compose plugin. Python 3.12+ is needed to run API tests locally.

1. Clone the repository.
2. Copy `.env.example` to `.env`.
3. Replace development values with locally generated secrets. Never reuse production credentials.
4. Start the stack:

```bash
docker compose up --build
```

5. Check [http://localhost:8000/healthz](http://localhost:8000/healthz) and open the web console at [http://localhost:8081](http://localhost:8081). The USB flasher requires a supported Chromium desktop browser and a USB data cable.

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
