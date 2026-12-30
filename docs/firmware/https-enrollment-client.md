# DRONE HTTPS enrollment client

## Implemented client boundary

\`nano_alien_enrollment_submit()\` implements the two-step Overlord
proof-of-possession exchange:

1. POST \`invitation_token\` and the device's URL-safe Base64 Ed25519 public
   key to \`/v1/nodes/enrollment/challenge\`.
2. Decode the returned 32-byte challenge, sign the canonical domain-separated
   proof using the existing identity module, and POST
   \`invitation_token\`, \`challenge\`, \`signature\`, \`hardware_profile_id\`,
   \`transport\`, and optional \`firmware_version\` to
   \`/v1/nodes/enrollment/complete\`.
3. Return the \`node_id\` from the pending-approval response.

The request fields, lengths, supported transport values, and proof format
match the current Overlord schemas and verifier. A successful result means
\`pending_approval\`; it does not mean the node is active, and it does not
return a bearer credential. An administrator must approve the node separately.

## TLS and secret handling

- The caller must supply an HTTPS base URL and a PEM CA trust anchor.
- ESP-TLS certificate validation and hostname checking remain enabled.
- Automatic HTTP redirects are disabled so invitation tokens are not
  forwarded to redirected endpoints.
- Request and response bodies have fixed, bounded buffers; oversized responses
  fail closed.
- Invitation tokens and proof material are never logged. Temporary request
  copies and cryptographic buffers are wiped before release where supported.
- No insecure TLS mode, plaintext HTTP fallback, or certificate-validation
  bypass is provided.

The caller is responsible for securely provisioning the Overlord CA trust
anchor and invitation token. This function does not persist either value.

## Caller responsibilities and limitations

- Supply a previously persisted, approved-for-use device identity. This
  function never creates or stores a private key.
- Call only after a user-initiated commissioning action and after the device
  has a network connection.
- Serialize enrollment attempts and handle invitation expiry/revocation
  through a fresh administrator-issued invitation.
- Keep the invitation token out of logs, crash reports, telemetry, and
  persistent storage unless a separately reviewed secure-storage design is
  provided.
- The client does not configure Wi-Fi, BLE, Ethernet, or USB. The transport
  enum only reports the transport used by a commissioning layer.
- The client does not store the pending node ID, poll for approval, receive
  the post-approval bearer credential, send heartbeats, or retry requests.
- The Overlord's current enrollment API does not issue a device credential in
  the completion response. Credential delivery after administrator approval
  requires a separately designed authenticated handoff.

No network request is made by the DRONE boot path. This API is an explicit
building block only; exact carrier-board provisioning, network configuration,
and hardware security validation remain separate work.
