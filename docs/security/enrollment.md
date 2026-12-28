# Device enrollment contract

## Current implementation slice

The API package contains:
- A cryptographically secure invitation-token generator.
- A SHA-256 digest helper so the raw invitation is not stored in the database.
- Constant-time digest comparison.
- Strict Pydantic request/response contracts.
- A PostgreSQL schema migration for invitations, nodes, scopes, and audit events.

These are foundations, not a complete enrollment endpoint. No invitation is issued, consumed, or approved until persistence transactions, administrator authentication, rate limiting, proof-of-possession, and audit integration are implemented together.

## Required enrollment transaction

1. Accept the invitation token only over TLS.
2. Hash the token and locate the invitation by digest.
3. Lock the invitation row inside a transaction.
4. Reject if revoked, expired, or already consumed.
5. Validate device proof-of-possession and hardware profile.
6. Create a node in `pending_approval`; mark the one-use invitation consumed atomically.
7. Write an audit event in the same transaction.
8. Require an authenticated administrator to approve the node and grant explicit scopes.
9. Provision a unique device credential only after approval; store only its fingerprint or verifier as appropriate.
10. Enforce rate limits and generic failure responses to reduce token enumeration.

## Invariants

- Discovery never authenticates a device.
- Invitations are single-use and distinct from device credentials.
- A pending node has no operational scopes.
- Revocation immediately blocks future authenticated requests.
- Device identity is independent of BLE/Wi-Fi/Internet transport.
- Do not log raw invitation tokens, private keys, or full credentials.
- Use database transactions and uniqueness constraints to prevent concurrent double consumption.
