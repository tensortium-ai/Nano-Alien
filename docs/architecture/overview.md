# Architecture overview

## Operating model
The Overlord is the initial Linux-hosted control plane. Drones are constrained edge nodes, not general-purpose container hosts. Ascension workers provide optional capacity for workloads beyond edge devices.

## Trust and enrollment
1. An administrator creates a high-entropy invitation with explicit scope and short expiry.
2. A device proves possession of its bootstrap identity over an authenticated provisioning channel.
3. The Overlord validates invitation, device proof, and replay protections.
4. The device remains pending until an administrator approves it.
5. Approval provisions a device-specific credential and scoped authorization.
6. Credentials can be rotated or revoked independently of transport.

BLE provisioning, Wi-Fi, and Internet are transports, not identities. Discovery never grants trust.

## Hybrid Hive authority
Central authority owns identity and global policy. Nodes retain bounded local autonomy and scheduling during connectivity loss. Synchronization reconciles permitted state after reconnection. Local safety policy takes precedence over remote work that would violate it.

## Lifecycle
Discovered -> Pending Enrollment -> Approved -> Active -> Offline/Degraded -> Revoked.

## Firmware lifecycle
A board profile selects the exact chip target and flash/partition configuration. Firmware comes from reproducible ESP-IDF builds. Signed manifests carry hashes, signatures, target compatibility, and rollout metadata. Devices verify before installation, report health after boot, and roll back when supported checks fail.

The USB web flasher validates browser support, chip/board compatibility, image layout, and user consent. It must not invent flash offsets or present placeholder artifacts as flashable firmware.

## Initial modules
The modular monolith contains identity, enrollment, nodes, topology, jobs, memory, firmware manifests, OTA orchestration, and administration. MQTT carries device messaging; PostgreSQL is the durable system of record; Redis Streams supports asynchronous internal work where appropriate.
