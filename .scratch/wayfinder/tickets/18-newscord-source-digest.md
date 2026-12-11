---
Status: resolved
Labels: wayfinder:research
Assignee: thaura (session 2026-12-11)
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

## Resolution

Researched 2026-12-11 against the primary sources (the OpenAPI spec at
`https://newscord.org/article-feed-openapi.json`, the ToS at
`https://newscord.org/terms`, "Last updated: 30 June 2026"; live unauthenticated
probes of `/api/v1/topics` and `/api/v1/articles`). Desk research, not legal
advice — same caveat as ticket 04.

**Decision: do not build the NewsCord source yet. The ticket's central gate —
whether programmatic ingestion into another product is permitted — is NOT
settled by any public document.** The resolution below records what was
verified, the design answers that *are* settled, and the exact evidence that
would unblock building.

### Q4 first, because it gates everything: terms

NewsCord's site ToS never mentions the Article Feed API, API keys, or
programmatic access — no API-specific terms exist publicly (`/tos`, `/api/terms`,
`/article-feed`, `/developers` all 404; websearch found nothing beyond the main
ToS). The relevant clause is §8 (Intellectual property), verbatim:

> "You may not copy, resell, or create derivative works from the service except
> as the law allows. **News headlines, article excerpts and source material
> remain the property of their respective owners and are used for analysis,
> commentary and reporting.**"

Two readings collide: §8's no-copy clause is broad enough to constrain storing
the API's returned text (including `sources[].text`, which §8 itself says
remains the property of third parties) — while simultaneously publishing an
authenticated, documented, rate-limited read-only feed whose spec says "Full
saved source texts and analysis included" is a strong implicit-licence argument.
§6 (Acceptable use) prohibits only automated *campaign submission* and
disruption, not automated reading.

What settles it: written confirmation from NewsCord (`admin@newscord.org` is the
site's contact) covering (a) programmatic ingestion into another product, (b)
permitted retention of `text` vs `sources[].text`, (c) attribution requirements
for the analysis text, and (d) how `ncf_` keys are issued and under what
licence. Until then: **nothing ships**. Fallback if the answer is no: manual
export/import of comparisons (the ticket's documented fallback), which keeps
the digest human-curated and outside the API terms entirely.

### Q1 — the API surface (verified, with corrections to the ticket's summary)

Confirmed as ticketed, plus: pagination responses carry a **`snapshot_at`**
(a pull is a point-in-time snapshot, not a stream — relevant to coverage
semantics); `next_url` alongside `next_cursor`; a nullable openly-licensed lead
`photo` whose `credit`/`licence`/`licence_url` display is *required*; `text`/
`headline`/`topic` are **nullable** with a `content_available` flag (the
synthesis text may be absent — `ArticleRecord` must tolerate that, as the
Guardian source skips body-less articles); both `Article` and `sources[]` items
declare `additionalProperties: true` — both evolve. Error envelope is
`{"error": {"code", "message"}}`. The default 3,600 req/key/hour is
**operator-configurable** — the client must read `X-RateLimit-*`/`Retry-After`
headers, never hardcode the number. Unauthenticated probes: clean 401s, no
data leaked, `Cache-Control: private, no-store`.

### Q2 — what the digest is: (b), review-packet-only

**Decision: the digest is a human-facing review-packet section and never
reaches the drafter.** Reasoning against the repo's posture
(`docs/research/injection-defences.md`): NewsCord's analysis is *derived,
untrusted commentary* — putting it into the drafter's retrieval corpus adds a
large injection surface, and its claims are not source-checkable the way outlet
text is, breaking the "every claim cites [a verifiable chunk]" discipline the
citation gate enforces. The human gate covers the digest instead. Option (a)
(retrieval-enrichment) is explicitly rejected for now; revisit only if the
terms answer lands AND an injection strategy for third-party analysis exists
(datamarking + section-level attribution).

### Q1-mapping — one story ≠ one ArticleRecord

The synthesis `text` is NewsCord's analytical commentary (their IP, per §8)
with a nullable body; `sources[].text` is third-party outlet text — exactly the
"full article text of publishers" that `docs/research/ingestion-legal.md`
identifies as the weakest storage case (Media Cloud precedent: derived metadata
outward, not publisher text). **Decision shape: store story *metadata* (story
URL/headline/topic/created_at as its own identity, `source_id="newscord"`) plus
`sources[].url`/`title` lists as match keys; keep `sources[].text` and the
synthesis `text` fetch-time-only (not persisted) until the terms answer says
otherwise.** `store_full_text=False` in the Source register.

### Q3 — matching/identity

URL-match flagged article URLs against `sources[].url`. The spine's URL dedup
deliberately colliding with `sources[].url` is correct — it *is* the same
article. But a NewsCord story URL (`Article.url`) is a *different* resource:
its own identity under `source_id="newscord"`, never deduped against outlet
URLs.

### Q5 — failure semantics

Clean fit with the existing runner invariants: opaque `next_cursor` →
success-only advance; 401/503 → loud `SourceFetchError`, coverage unknown;
429 + `Retry-After` handled in the client (headers are CORS-exposed so the
client can read them). One wrinkle: pagination params say "preserve topic and
dates" across pages — the client must carry filters through the cursor loop
(the Guardian page-loop analogue).

### Unblocking checklist (all four needed before the build slice)

1. Written terms answer from NewsCord (ingestion permitted? retention?
   attribution? key issuance).
2. If permitted: task slice "NewsCord source adapter → metadata store"
   (`store_full_text=False`), digest-in-review-packet second.
3. If refused: document the manual export/import fallback here and close.
4. Either way, the digest decision above (review-packet-only) stands — it does
   not depend on the terms answer, only on how much of the API's data may be
   stored.
