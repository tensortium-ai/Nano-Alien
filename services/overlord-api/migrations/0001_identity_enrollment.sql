-- Initial PostgreSQL identity/enrollment schema.
-- Apply through the deployment migration runner; do not execute manually on production.

CREATE TABLE IF NOT EXISTS node_invitations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    token_digest CHAR(64) NOT NULL UNIQUE,
    created_by TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at TIMESTAMPTZ NOT NULL,
    consumed_at TIMESTAMPTZ,
    revoked_at TIMESTAMPTZ,
    max_uses INTEGER NOT NULL DEFAULT 1 CHECK (max_uses = 1),
    CHECK (expires_at > created_at)
);

CREATE TABLE IF NOT EXISTS nodes (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    hardware_profile_id TEXT NOT NULL,
    state TEXT NOT NULL DEFAULT 'pending_approval'
        CHECK (state IN ('pending_approval', 'active', 'offline', 'revoked')),
    transport TEXT NOT NULL
        CHECK (transport IN ('ble', 'wifi', 'ethernet', 'usb')),
    firmware_version TEXT,
    credential_fingerprint TEXT UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    approved_at TIMESTAMPTZ,
    last_seen_at TIMESTAMPTZ,
    revoked_at TIMESTAMPTZ,
    CHECK (
        (state = 'active' AND approved_at IS NOT NULL AND credential_fingerprint IS NOT NULL)
        OR state <> 'active'
    )
);

CREATE INDEX IF NOT EXISTS nodes_state_last_seen_idx
    ON nodes (state, last_seen_at);

CREATE TABLE IF NOT EXISTS node_scopes (
    node_id UUID NOT NULL REFERENCES nodes(id) ON DELETE CASCADE,
    scope TEXT NOT NULL,
    granted_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    granted_by TEXT NOT NULL,
    PRIMARY KEY (node_id, scope)
);

CREATE TABLE IF NOT EXISTS security_audit_events (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    actor TEXT NOT NULL,
    event_type TEXT NOT NULL,
    subject_id UUID,
    correlation_id UUID,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE INDEX IF NOT EXISTS security_audit_subject_time_idx
    ON security_audit_events (subject_id, occurred_at DESC);
