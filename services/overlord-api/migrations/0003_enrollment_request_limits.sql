-- Privacy-preserving fixed-window budgets for public enrollment endpoints.
-- client_key is an HMAC digest; raw client addresses are never persisted.
CREATE TABLE IF NOT EXISTS enrollment_request_buckets (
    client_key CHAR(64) NOT NULL,
    window_started_at TIMESTAMPTZ NOT NULL,
    request_count INTEGER NOT NULL CHECK (request_count > 0),
    PRIMARY KEY (client_key, window_started_at)
);

CREATE INDEX IF NOT EXISTS enrollment_request_buckets_window_idx
    ON enrollment_request_buckets (window_started_at);
