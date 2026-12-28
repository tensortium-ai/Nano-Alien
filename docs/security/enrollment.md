# Device enrollment contract

## Implemented foundation

The API package provides secure invitation-token generation and hashing, strict Pydantic contracts, the PostgreSQL identity schema, transactional invitation consumption, and administrator-only invitation issuance/revocation endpoints.

`POST /v1/invitations` issues a single-use token, stores only its SHA-256 digest, records an audit event, and returns the raw token once. `POST /v1/invitations/{id}/revoke` revokes an unused invitation and audits the action. Both endpoints require the configured `NANO_ALIEN_ADMIN_TOKEN` bearer credential and a working `DATABASE_URL`. The admin dependency fails closed if its credential is unset and compares supplied credentials in constant time.

The current bootstrap admin token is a single-operator bridge for early deployment. It must be a high-entropy secret delivered through a secret manager/environment injection, used only over TLS, and rotated if exposed. Do not commit it to Git. Before multi-operator production use, replace it with an identity provider, per-user roles, scoped authorization, and auditable credential lifecycle.

`consume_invitation` locks the invitation row with `SELECT ... FOR UPDATE`, rejects missing, expired, revoked, or consumed invitations with one generic error, inserts a node in `pending_approval`, marks the invitation consumed, and writes an audit event in one transaction. Any failure rolls back the complete operation.

## Proof-of-possession primitive

`app.security.proof_of_possession` now defines a domain-separated Ed25519 signature message over a 32-byte challenge and the SHA-256 digest of the invitation token. The verifier accepts URL-safe Base64 public key, challenge, and signature fields, rejects malformed lengths, and returns a SHA-256 public-key fingerprint only for a valid signature. A proof cannot be reused with a different challenge, invitation token, or public key. The raw invitation token is never placed in the signed message.

This is a cryptographic primitive, not an enrollment endpoint or a complete challenge protocol. The server must generate unpredictable challenges, persist only a challenge digest, bind the challenge to the submitted public key and invitation digest, enforce a short expiry and single use, and atomically consume the challenge and invitation after successful verification. No public device-enrollment route is exposed until those persistence and transaction guarantees exist.

## Still required before production device enrollment

- Device proof-of-possession bound to a hardware-backed or securely provisioned key.
- Authenticated administrator approval and explicit scope assignment.
- Credential provisioning only after approval.
- Rate limiting, request-size limits, TLS enforcement, and operational monitoring.
- PostgreSQL integration tests exercising concurrent requests against a real database.
- Connection pooling, database-aware readiness, and a production migration runner.

## Invariants

- Discovery never authenticates a device.
- Invitations are single-use and distinct from device credentials.
- A pending node has no operational scopes.
- Revocation immediately blocks future authenticated requests.
- Device identity is independent of BLE/Wi-Fi/Internet transport.
- Do not log raw invitation tokens, private keys, or full credentials.
- Database row locks, transactions, and uniqueness constraints prevent concurrent double consumption.
