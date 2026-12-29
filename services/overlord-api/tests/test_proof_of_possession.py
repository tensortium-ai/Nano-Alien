import base64

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from app.security.proof_of_possession import (
    enrollment_signed_message,
    verify_enrollment_proof,
)


def b64(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).decode("ascii").rstrip("=")


def keypair():
    private = Ed25519PrivateKey.generate()
    public = private.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    return private, public


def test_valid_signature_returns_stable_public_key_fingerprint():
    private, public = keypair()
    challenge = b"c" * 32
    token = "single-use-invitation-token"
    signature = private.sign(enrollment_signed_message(challenge, token))

    fingerprint = verify_enrollment_proof(
        public_key_b64=b64(public),
        challenge_b64=b64(challenge),
        signature_b64=b64(signature),
        invitation_token=token,
    )

    import hashlib
    assert fingerprint == hashlib.sha256(public).hexdigest()


def test_signature_cannot_be_replayed_with_another_challenge():
    private, public = keypair()
    signature = private.sign(
        enrollment_signed_message(b"a" * 32, "invitation-token")
    )
    assert verify_enrollment_proof(
        public_key_b64=b64(public),
        challenge_b64=b64(b"b" * 32),
        signature_b64=b64(signature),
        invitation_token="invitation-token",
    ) is None


def test_signature_is_bound_to_invitation_token():
    private, public = keypair()
    challenge = b"z" * 32
    signature = private.sign(enrollment_signed_message(challenge, "token-one"))
    assert verify_enrollment_proof(
        public_key_b64=b64(public),
        challenge_b64=b64(challenge),
        signature_b64=b64(signature),
        invitation_token="token-two",
    ) is None


def test_signature_cannot_be_verified_by_another_public_key():
    private, public = keypair()
    _, other_public = keypair()
    challenge = b"q" * 32
    signature = private.sign(enrollment_signed_message(challenge, "token"))
    assert verify_enrollment_proof(
        public_key_b64=b64(other_public),
        challenge_b64=b64(challenge),
        signature_b64=b64(signature),
        invitation_token="token",
    ) is None


@pytest.mark.parametrize(
    "field,value",
    [
        ("public_key_b64", "bad"),
        ("challenge_b64", b64(b"short")),
        ("signature_b64", b64(b"short")),
    ],
)
def test_malformed_proof_fields_are_rejected(field, value):
    private, public = keypair()
    challenge = b"n" * 32
    signature = private.sign(enrollment_signed_message(challenge, "token"))
    values = {
        "public_key_b64": b64(public),
        "challenge_b64": b64(challenge),
        "signature_b64": b64(signature),
        "invitation_token": "token",
    }
    values[field] = value
    with pytest.raises(ValueError):
        verify_enrollment_proof(**values)


def test_message_requires_fixed_size_challenge():
    with pytest.raises(ValueError, match="32 bytes"):
        enrollment_signed_message(b"short", "token")
