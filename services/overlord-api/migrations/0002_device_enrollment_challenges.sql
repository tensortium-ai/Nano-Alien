-- Persist one-time device challenges without storing the raw challenge.
CREATE TABLE IF NOT EXISTS node_enrollment_challenges (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    challenge_digest CHAR(64) NOT NULL UNIQUE,
    invitation_id UUID NOT NULL REFERENCES node_invitations(id) ON DELETE CASCADE,
    public_key BYTEA NOT NULL CHECK (octet_length(public_key) = 32),
    created_at TIMESTAMPTZ NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    consumed_at TIMESTAMPTZ,
    CHECK (expires_at > created_at)
);

CREATE INDEX IF NOT EXISTS node_enrollment_challenges_invitation_expiry_idx
    ON node_enrollment_challenges (invitation_id, expires_at);

-- Supports the transactional per-invitation issuance quota.
CREATE INDEX IF NOT EXISTS node_enrollment_challenges_invitation_created_idx
    ON node_enrollment_challenges (invitation_id, created_at DESC);
