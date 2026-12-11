-- Preserve the original evidence when a news article is re-chunked.
ALTER TABLE chunks ADD COLUMN archived boolean NOT NULL DEFAULT false;
ALTER TABLE chunks DROP CONSTRAINT chunks_article_id_seq_key;
CREATE UNIQUE INDEX chunks_active_article_seq ON chunks (article_id, seq)
    WHERE NOT archived;
CREATE INDEX draft_citations_chunk_idx ON draft_citations (chunk_id);
