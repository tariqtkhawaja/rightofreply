---
Status: open
Labels: wayfinder:research
Assignee:
Blocked-by: 17-retrieval-draft-review.md
---
# NewsCord as a second source + the comparison digest

## Question

Feed NewsCord's coverage-comparison data into the right-of-reply feature. Unlike
ticket 07 (where Guardian was chosen as MVP source), here the questions are what
NewsCord *adds*, how it enters the pipeline, and what "the digest" actually is.
Research first; do not build in the same session.

## What's already established (verified 2026-12-11)

- NewsCord exposes a **public, documented Article Feed API**:
  `https://newscord.org/api/v1` — OpenAPI spec at
  `https://newscord.org/article-feed-openapi.json`. Read-only, bearer-key
  (`ncf_` keys, dedicated to the feed — not org/MCP keys), default 3,600
  req/key/UTC-hour, 429s carry `Retry-After`, responses `private/no-store`.
- Endpoints: `GET /articles` (topic/from/to/limit/cursor pagination, ≤50/page),
  `GET /articles/{id}` (URL-encoded `collection_id`), `GET /topics`.
- An article is a **story**: one event aggregated across outlets — `text` (the
  analysis), `sources[]` (per-outlet saved source text + title + URL), `topic`,
  plus evolving `metadata` (analysis fields "evolve over time" — the schema
  explicitly allows additional properties).
- Map convention: NewsCord is a **companion, not a dependency** — nothing in the
  code touches it today. This ticket is where that stance is re-decided, as a
  second `Source` behind the existing seam.

## Questions to resolve

1. **Mapping to the `Source` shape (ticket 07).** A NewsCord story is not one
   article: is one story one `ArticleRecord` (the synthesis `text` as body),
   one per outlet (`sources[]` flattened), or a new kind? The `Source` shape's
   `terms_tier` + attribution register was designed for single-outlet sources;
   a multi-outlet aggregate needs its own terms/attribution story (NewsCord's
   saved source texts are their own copyright question — what are we permitted
   to store and cite?).
2. **What the digest is.** Tariq's framing: "a digest of all the different
   comparisons they provide, as part of the right-of-reply feature." Concretely:
   when a flag's article is (or matches) a NewsCord story, the review packet for
   the draft shows **how coverage diverged** — which outlets led with what, the
   outlet mix, what the analysis says the coverage left out. Decide: is the
   digest (a) retrieval-enrichment (NewsCord analysis chunks join the news
   corpus, so the drafter can cite divergence), (b) a separate review-packet
   section (human-facing only, never reaches the drafter), or (c) both — and
   whether (a) is even desirable given injection surface + "every claim cites"
   discipline.
3. **Matching/identity.** How does a flagged article link to its NewsCord story?
   URL match against `sources[].url` is the obvious key; the feed's `from/to` +
   `topic` filters bound the candidate set. Decide dedup semantics given the
   spine dedups by URL — NewsCord story URLs vs the underlying outlet URLs will
   collide deliberately.
4. **Key + terms of use.** How `ncf_` keys are issued, whether the ToS permit
   programmatic ingestion into another product, storage/retention of
   `sources[].text` vs on-fetch-only. Ticket 04's legal research pattern applies.
5. **Failure semantics.** Same invariants as every source: success-only cursor
   (opaque `next_cursor`), loud failure, coverage unknown on failure. 429 +
   `Retry-After` handling belongs in the client, not the runner.

## Deliverable

A resolution in this file (decision + reasoning), and — if built next — a task
slice ticket (18) sized to one session: likely "NewsCord source adapter → store"
first, digest-in-review-packet second. Nothing ships without the terms question
answered; if NewsCord's ToS forbid it, the resolution says so and the fallback
(manual export/import of comparisons) is documented.
