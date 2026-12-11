-- Ticket 09: the `articles` table is the pipeline spine — one row per unique
-- article URL, `status` making every stage resumable, nullable
-- `classified_concerns` distinct from false (null means not-yet-classified).
-- Chunks/embeddings (ticket 08) and flags (ticket 09) get their own tables in
-- later slices; this is the spine only.

CREATE TABLE articles (
    id            BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_id     TEXT        NOT NULL,
    url           TEXT        NOT NULL UNIQUE,
    published_at  TIMESTAMPTZ,
    updated_at    TIMESTAMPTZ,
    attribution   TEXT,
    headline      TEXT        NOT NULL,
    body_text     TEXT        NOT NULL,
    status        TEXT        NOT NULL DEFAULT 'ingested'
                              CHECK (status IN
                                  ('ingested', 'stored', 'embedded',
                                   'classified', 'flagged')),
    classified_concerns BOOLEAN,
    ingested_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    state_changed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX articles_status_idx ON articles (status);
CREATE INDEX articles_source_published_idx ON articles (source_id, published_at);

-- Ticket 07: the per-source cursor advances on success only. One row per
-- source; a missing row means the source has never been pulled (unknown
-- coverage — never synthesized into an "all clear").
CREATE TABLE ingestion_cursors (
    source_id      TEXT PRIMARY KEY,
    cursor_value   TEXT NOT NULL,
    advanced_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
