-- Ticket 09/16: flags. A flag is reviewable evidence that an article concerns
-- the organisation or its causes — never a boolean on the article. Lifecycle
-- per ticket 09: raised (machine-raised, awaiting review) → confirmed /
-- dismissed (human decisions, recorded and kept as history). Re-classification
-- on config change re-runs the stage; only unresolved (`raised`) flags are
-- replaced — reviewed flags are history and survive.

CREATE TABLE flags (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    article_id      BIGINT NOT NULL REFERENCES articles (id) ON DELETE CASCADE,
    tier            TEXT    NOT NULL CHECK (tier IN ('direct-mention', 'cause')),
    matched_terms   TEXT[]  NOT NULL DEFAULT '{}',
    supporting_quote TEXT   NOT NULL,
    quote_verified  BOOLEAN NOT NULL DEFAULT FALSE,
    review_state    TEXT    NOT NULL DEFAULT 'raised'
                              CHECK (review_state IN
                                  ('raised', 'confirmed', 'dismissed', 'drafted')),
    raised_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    reviewed_at     TIMESTAMPTZ,
    UNIQUE (article_id, tier, supporting_quote)
);

CREATE INDEX flags_article_idx ON flags (article_id);
CREATE INDEX flags_review_state_idx ON flags (review_state);
