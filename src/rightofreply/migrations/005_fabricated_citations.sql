-- Ticket 17 follow-up: fabricated citations are evidence, not noise. A
-- citation the drafter claims against a chunk that does not exist is stored
-- UNVERIFIED for review (the gate used to drop it silently — review never
-- saw the fabrication). Nullable chunk_id + an 'unknown' corpus value carry
-- the "names no real chunk" case; cited_text and the stored FALSE verdict
-- are what review acts on.

ALTER TABLE draft_citations ALTER COLUMN chunk_id DROP NOT NULL;
ALTER TABLE draft_citations DROP CONSTRAINT draft_citations_corpus_check;
ALTER TABLE draft_citations
    ADD CONSTRAINT draft_citations_corpus_check
    CHECK (corpus IN ('news', 'org', 'unknown'));

-- A stored citation must point at a real chunk unless it is the fabricated
-- kind (chunk_id IS NULL, corpus 'unknown', never verified).
ALTER TABLE draft_citations
    ADD CONSTRAINT draft_citations_chunk_known
    CHECK (
        (chunk_id IS NOT NULL AND corpus IN ('news', 'org'))
        OR (chunk_id IS NULL AND corpus = 'unknown' AND quote_verified = FALSE)
    );
