"""Ed25519 proof-of-possession primitives for device enrollment.

The caller must supply a fresh, server-issued challenge and enforce its
single-use/expiry state in the same transaction that consumes an invitation.
This module performs signature verification only; it does not create trust
from a public key or replace administrator approval.
"""
import base64
import hashlib
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

_DOMAIN = b"NANO-ALIEN-DEVICE-ENROLLMENT-V1\\x00"


def _decode_urlsafe(value: str, *, expected_bytes: int, field: str) -> bytes:
    if not isinstance(value, str) or not value or len(value) > 512:
        raise ValueError(f"{field} is malformed")
    try:
        raw = base64.b64decode(value + "=" * (-len(value) % 4), altchars=b"-_", validate=True)
    except (ValueError, TypeError) as exc:
        raise ValueError(f"{field} is malformed") from exc
    if len(raw) != expected_bytes:
        raise ValueError(f"{field} must decode to {expected_bytes} bytes")
    return raw


def enrollment_signed_message(challenge: bytes, invitation_token: str) -> bytes:
    """Canonical, domain-separated bytes the device must sign."""
    if len(challenge) != 32:
        raise ValueError("challenge must be exactly 32 bytes")
    if not invitation_token or len(invitation_token) > 512:
        raise ValueError("invitation token is malformed")
    token_digest = hashlib.sha256(invitation_token.encode("utf-8")).digest()
    return _DOMAIN + challenge + token_digest


def verify_enrollment_proof(
    *, public_key_b64: str, challenge_b64: str, signature_b64: str, invitation_token: str
) -> str | None:
    """Return the SHA-256 public-key fingerprint on success, else None.

    Malformed encodings raise ValueError. Invalid signatures return None.
    The raw invitation token is included only as a digest in the signed message.
    """
    public_key_bytes = _decode_urlsafe(
        public_key_b64, expected_bytes=32, field="public_key"
    )
    challenge = _decode_urlsafe(challenge_b64, expected_bytes=32, field="challenge")
    signature = _decode_urlsafe(signature_b64, expected_bytes=64, field="signature")
    message = enrollment_signed_message(challenge, invitation_token)
    try:
        Ed25519PublicKey.from_public_bytes(public_key_bytes).verify(signature, message)
    except InvalidSignature:
        return None
    return hashlib.sha256(public_key_bytes).hexdigest()
