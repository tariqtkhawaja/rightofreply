-- Ticket 17: drafts. One flag review → one cited draft, versioned. A draft is
-- structured data (text + citations), never prose-only — the citation gate is
-- mechanical, so the citations live in their own table and every draft must
-- carry at least one or the stage refuses (ticket 11: zero-citation drafts
-- rejected). Review lifecycle per ticket 09: drafted → approved, approval
-- recorded per version; a re-draft after a flag's article update creates a
-- new version — approved drafts are history and survive.

CREATE TABLE drafts (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    flag_id         BIGINT NOT NULL REFERENCES flags (id) ON DELETE CASCADE,
    version         INTEGER NOT NULL,
    text            TEXT    NOT NULL,
    -- The drafter's own account of grounding: refusal states per ticket 11 —
    -- 'drafted' (citations present) or 'no-retrievable-coverage' /
    -- 'no-org-position' (the drafter was never invoked on empty retrieval).
    refusal_state   TEXT    NOT NULL DEFAULT 'none'
                              CHECK (refusal_state IN
                                  ('none', 'no-retrievable-coverage', 'no-org-position')),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    approved_at     TIMESTAMPTZ,
    UNIQUE (flag_id, version)
);

CREATE INDEX drafts_flag_idx ON drafts (flag_id);

CREATE TABLE draft_citations (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    draft_id        BIGINT NOT NULL REFERENCES drafts (id) ON DELETE CASCADE,
    seq             INTEGER NOT NULL,
    chunk_id        BIGINT NOT NULL REFERENCES chunks (id),
    corpus          TEXT    NOT NULL CHECK (corpus IN ('news', 'org')),
    cited_text      TEXT    NOT NULL,
    -- Mechanical proof, re-verifiable at any time: the citation gate's
    -- verdict at draft time, stored so review doesn't re-run the gate to
    -- trust it.
    quote_verified  BOOLEAN NOT NULL DEFAULT FALSE,
    UNIQUE (draft_id, seq)
);

CREATE INDEX draft_citations_draft_idx ON draft_citations (draft_id);
