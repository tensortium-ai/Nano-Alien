-- Separate device bearer credentials from enrollment public-key fingerprints.
CREATE TABLE IF NOT EXISTS node_credentials (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    node_id UUID NOT NULL REFERENCES nodes(id) ON DELETE CASCADE,
    credential_digest CHAR(64) NOT NULL UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at TIMESTAMPTZ,
    last_used_at TIMESTAMPTZ,
    revoked_at TIMESTAMPTZ,
    CHECK (expires_at IS NULL OR expires_at > created_at)
);
CREATE INDEX IF NOT EXISTS node_credentials_node_active_idx ON node_credentials (node_id) WHERE revoked_at IS NULL;
CREATE INDEX IF NOT EXISTS node_credentials_expiry_idx ON node_credentials (expires_at) WHERE revoked_at IS NULL;
