# Device enrollment security

Nano Alien device enrollment is a gated, auditable process. Discovery is never
proof of identity. An invitation is a high-entropy, single-use bearer credential;
a device must also prove possession of its Ed25519 private key before it can
enter the pending-approval state.

## Challenge and proof lifecycle

1. An administrator issues a single-use invitation. Only its SHA-256 digest is
   persisted; the raw token is returned once.
2. The device generates or loads an Ed25519 key pair and sends its raw 32-byte
   public key with the invitation token to the challenge-issuance service.
3. The service locks and validates the invitation, generates a cryptographically
   random 32-byte challenge with a five-minute lifetime, and stores only the
   challenge digest, invitation association, and public key.
4. The device signs the canonical message defined in
   `app.security.proof_of_possession.enrollment_signed_message`: a
   domain-separation prefix, the challenge bytes, and the SHA-256 digest of the
   invitation token. The raw invitation token is not embedded in the signed
   message.
5. Completion locks the invitation first and then the matching challenge,
   verifies expiry and single-use state, verifies the Ed25519 signature, creates
   a pending node with the public-key fingerprint, consumes both credentials,
   and writes the audit event in one database transaction.
6. An administrator must separately approve the pending node and assign scopes.

Challenge issuance is capped at five per invitation in a rolling fifteen-minute window. The invitation row lock serializes concurrent issuance attempts, so this quota is enforced in PostgreSQL rather than process-local memory. The challenge and invitation are independently single-use. Invalid signatures
raise a generic enrollment rejection and do not consume either credential.
Challenges are bound to both an invitation and the public key that was supplied
when the challenge was issued. Raw challenge values are returned once and are
never persisted or logged.

## Implemented service boundary

The database-backed primitives are in
`app.services.device_challenges`. The schema is migration
`0002_device_enrollment_challenges.sql`. They deliberately are not exposed as
public API routes yet: request rate limits, transport-level abuse controls,
device key provisioning/persistence, API request schemas, and end-to-end
PostgreSQL concurrency tests must be completed before enabling remote callers.

The existing bootstrap administrator token remains a temporary single-operator
control. Production deployment still requires multi-user identity, RBAC,
secret rotation, TLS, rate limiting, monitoring, migration orchestration, and
PostgreSQL integration tests. Never place production secrets or private device
keys in Git.
