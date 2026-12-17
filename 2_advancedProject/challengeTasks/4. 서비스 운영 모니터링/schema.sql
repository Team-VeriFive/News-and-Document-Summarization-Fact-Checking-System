CREATE TABLE IF NOT EXISTS evaluation.service_metrics (
    metric_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    job_id TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('done', 'error')),
    started_at TIMESTAMPTZ NOT NULL,
    finished_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    total_ms DOUBLE PRECISION,
    generation_ms DOUBLE PRECISION,
    retrieval_ms DOUBLE PRECISION,
    model TEXT,
    source_count INTEGER,
    insufficient BOOLEAN,
    is_followup BOOLEAN,
    error_stage TEXT,
    error_type TEXT
);

CREATE INDEX IF NOT EXISTS idx_service_metrics_finished_at
    ON evaluation.service_metrics (finished_at DESC);

CREATE INDEX IF NOT EXISTS idx_service_metrics_status_finished
    ON evaluation.service_metrics (status, finished_at DESC);
