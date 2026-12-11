-- Ticket 11/08: chunks + embeddings. Two corpora from day one with a `corpus`
-- discriminator; citation metadata rides on every chunk; vectors live in a
-- dedicated table keyed by chunk with per-row model/dimensions metadata
-- (re-embedding is a table operation, never an ALTER). No vector index at
-- launch — exact cosine in indexable query form (HNSW is the documented
-- upgrade path). pgvector >= 0.7.0 assumed.

CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE chunks (
    id           BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    corpus       TEXT        NOT NULL CHECK (corpus IN ('news', 'org')),
    article_id   BIGINT REFERENCES articles (id) ON DELETE CASCADE,
    -- org-policy documents are not articles; their source record lives here
    document_key TEXT,
    seq          INTEGER     NOT NULL,
    headline     TEXT,
    text         TEXT        NOT NULL,
    CHECK (
        (corpus = 'news' AND article_id IS NOT NULL AND document_key IS NULL)
        OR (corpus = 'org' AND document_key IS NOT NULL AND article_id IS NULL)
    ),
    UNIQUE (article_id, seq),
    UNIQUE (document_key, seq)
);

CREATE INDEX chunks_corpus_idx ON chunks (corpus);
CREATE INDEX chunks_article_idx ON chunks (article_id);

CREATE TABLE embeddings (
    chunk_id   BIGINT PRIMARY KEY REFERENCES chunks (id) ON DELETE CASCADE,
    embedding  vector(1536) NOT NULL,
    model      TEXT    NOT NULL,
    dimensions INTEGER NOT NULL,
    embedded_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
