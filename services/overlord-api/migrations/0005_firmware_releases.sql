-- Immutable firmware release metadata and Ed25519 signatures.
-- Artifact bytes are published by a separate build/release pipeline.
CREATE TABLE IF NOT EXISTS firmware_releases (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    board_profile_id TEXT NOT NULL,
    firmware_version TEXT NOT NULL,
    chip_target TEXT NOT NULL,
    artifact_url TEXT NOT NULL CHECK (artifact_url LIKE 'https://%'),
    artifact_sha256 CHAR(64) NOT NULL CHECK (artifact_sha256 ~ '^[0-9a-f]{64}$'),
    artifact_size_bytes BIGINT NOT NULL CHECK (artifact_size_bytes > 0),
    partition_layout_id TEXT NOT NULL,
    min_bootloader_version TEXT,
    abi TEXT NOT NULL,
    manifest JSONB NOT NULL,
    signature_b64 TEXT NOT NULL,
    signing_key_id TEXT NOT NULL,
    published_by TEXT NOT NULL,
    published_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (board_profile_id, firmware_version)
);

CREATE INDEX IF NOT EXISTS firmware_releases_latest_idx
    ON firmware_releases (board_profile_id, published_at DESC, id DESC);
