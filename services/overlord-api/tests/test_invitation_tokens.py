import pytest

from app.security.invitations import (
    generate_invitation_token,
    hash_invitation_token,
    invitation_token_matches,
)


def test_generated_token_is_url_safe_and_verifiable() -> None:
    token = generate_invitation_token()
    digest = hash_invitation_token(token)

    assert len(token) >= 40
    assert len(digest) == 64
    assert invitation_token_matches(token, digest)


def test_each_generated_token_is_unique() -> None:
    assert generate_invitation_token() != generate_invitation_token()


def test_token_hash_does_not_match_another_token() -> None:
    digest = hash_invitation_token("first-token")
    assert not invitation_token_matches("second-token", digest)


@pytest.mark.parametrize("token", ["", "x" * 513])
def test_hash_rejects_invalid_token_size(token: str) -> None:
    with pytest.raises(ValueError):
        hash_invitation_token(token)


def test_verifier_rejects_malformed_digest() -> None:
    assert not invitation_token_matches("candidate", "not-a-digest")
