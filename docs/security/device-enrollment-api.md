# Device enrollment API

The device enrollment endpoints implement invitation-bound Ed25519 proof of possession.

## Challenge

`POST /v1/nodes/enrollment/challenge`

Request fields:
- `invitation_token`: one-use administrator-issued invitation.
- `public_key`: unpadded URL-safe Base64 encoding of the 32-byte Ed25519 public key.

The service validates the invitation, stores the public key and only a SHA-256 digest of a random 32-byte challenge, and returns the challenge once. Challenges expire after five minutes. Each invitation can issue at most five challenges in a rolling fifteen-minute window.

## Completion

`POST /v1/nodes/enrollment/complete`

Request fields:
- `invitation_token`
- `challenge`: returned challenge.
- `signature`: unpadded URL-safe Base64 Ed25519 signature over the domain-separated challenge + invitation binding.
- `hardware_profile_id`
- `transport`: `wifi`, `ble`, `ethernet`, or `usb`.
- optional `firmware_version`

A successful proof atomically consumes the invitation and challenge, creates a node in `pending_approval`, and writes an audit event. Discovery alone never enrolls a node. The invitation token and challenge must not be logged by clients, proxies, or application instrumentation.

## Transport abuse limits

Both public routes use PostgreSQL-backed fixed fifteen-minute request windows. Challenge issuance is limited to 10 requests per client address; completion is limited to 20. The client address is taken from the ASGI socket peer; `X-Forwarded-For` is deliberately ignored until a trusted-proxy configuration is implemented. The rate-limit table stores an HMAC digest, not the address.

Set `NANO_ALIEN_RATE_LIMIT_SECRET` to a random secret of at least 32 characters on every API instance, and keep it consistent across instances. The service fails closed with HTTP 503 when it is absent or too short. Rotate it only with an operational plan for clearing or allowing old rate-limit buckets to expire.

The fixed-window table currently has an index for maintenance, but automated retention/cleanup is not yet implemented. Add a scheduled deletion of old buckets before operating at sustained production scale. These limits are an initial transport control, not a substitute for upstream DDoS protection, trusted-proxy configuration, monitoring, or per-network abuse analysis.
