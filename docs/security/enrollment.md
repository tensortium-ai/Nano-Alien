# Device enrollment contract

## Implemented foundation

The API package provides secure invitation-token generation and hashing, strict Pydantic request/response contracts, the PostgreSQL identity schema, and a transactional enrollment primitive (`app.services.enrollment.consume_invitation`).

`consume_invitation` locks the invitation row with `SELECT ... FOR UPDATE`, rejects missing, expired, revoked, or consumed invitations with one generic error, inserts a node in `pending_approval`, marks the invitation consumed, and writes an audit event in the same transaction. Any failure rolls back the complete operation. The function accepts a psycopg-compatible connection but does not create an endpoint or connection pool itself.

## Still required before production enrollment

- Authenticated, authorized invitation issuance and revocation endpoints.
- Device proof-of-possession bound to a hardware-backed or securely provisioned key.
- Authenticated administrator approval and explicit scope assignment.
- Credential provisioning only after approval.
- Rate limiting, request-size limits, TLS enforcement, and operational monitoring.
- PostgreSQL integration tests exercising concurrent requests against a real database.

## Invariants

- Discovery never authenticates a device.
- Invitations are single-use and distinct from device credentials.
- A pending node has no operational scopes.
- Revocation immediately blocks future authenticated requests.
- Device identity is independent of BLE/Wi-Fi/Internet transport.
- Do not log raw invitation tokens, private keys, or full credentials.
- Database row locks, transactions, and uniqueness constraints prevent concurrent double consumption.
