# Node runtime API

This document describes the device-facing runtime endpoints currently implemented by the Overlord API. All endpoints use HTTPS outside local development.

## Authentication

After an administrator approves an enrolled node, the approval response contains a random bearer credential exactly once. Store it in the device's protected storage where the chip supports an appropriate secure-storage configuration. The server stores only a SHA-256 digest of the credential.

Send the credential as:

```http
Authorization: Bearer <node-credential>
```

Do not send the enrollment invitation token as a runtime credential. Do not log bearer credentials or include them in telemetry.

## Read the node's own profile

`GET /v1/nodes/self/profile`

Requires the `node:read:self` scope. The authenticated identity is derived from the credential; clients cannot select another node ID. The response contains the node's own identity, state, hardware profile, transport/firmware metadata, and granted scopes. A credential without the required scope receives `403`.

## Send a heartbeat

`POST /v1/nodes/self/heartbeat`

Requires the `node:heartbeat` scope. Example request:

```http
POST /v1/nodes/self/heartbeat
Authorization: Bearer <node-credential>
Content-Type: application/json

{
  "firmware_version": "0.1.0",
  "transport": "wifi"
}
```

The node ID is derived from the bearer credential. The server updates the node's last-seen timestamp and the supplied optional firmware/transport metadata. A credential without the required scope receives `403`.

## Administrator lifecycle operations

These operations require the Overlord administrator bearer token, not a node credential:

- `GET /v1/nodes` — list enrolled nodes.
- `GET /v1/nodes/{node_id}` — inspect one node and its scopes.
- `POST /v1/nodes/{node_id}/approve` — approve a pending node and issue its first credential.
- `POST /v1/nodes/{node_id}/revoke` — revoke the node and its credentials.
- `GET /v1/nodes/{node_id}/credentials` — list credential IDs and lifecycle timestamps/status (never secret values or digests).\n- `POST /v1/nodes/{node_id}/credentials/{credential_id}/revoke` — revoke one credential without affecting the node's other credentials.\n- `POST /v1/nodes/{node_id}/credentials/rotate` — revoke existing credentials and issue a replacement, disclosed once.

Credential rotation is a security-sensitive recovery action. Update the device's stored credential securely after receiving the response; the old credential is no longer valid. If the response is lost, rotate again rather than attempting to recover the previous secret.

## Current limitations

- The bootstrap administrator credential is a single operator secret; fine-grained administrator roles are not implemented.
- Credential expiry is stored and enforced, but setting expiry during issuance is not yet exposed as an administrator option.
- Trusted reverse-proxy handling is not configured; the API does not trust client-supplied `X-Forwarded-For`.
- These endpoints do not yet publish heartbeat events to MQTT or a scheduler.
- Local safety behavior on a device must not depend on successful heartbeat delivery.
