---
Status: closed
Labels: wayfinder:task
Assignee: thaura (session 2026-12-11)
Blocked-by: 09-pipeline-design.md, 10-injection-strategy.md, 12-synthetic-corpus.md
---
# Classify + flag: third pipeline slice

## Question

Ticket 09's session 3: the Classify+Flag stage over `embedded` articles. All design
decisions are closed — do not re-litigate:

- **Ticket 09 (staging)**: two-tier classification — Tier 1 direct mentions
  (deterministic name/alias matching, no LLM); Tier 2 causes (config-declared cause
  terms and seed entities → LLM classifier returns verdict + **supporting quote** from
  the article, so every flag carries reviewable evidence). No sentiment/stance/urgency
  scoring. `classified_concerns` nullable boolean on the spine (null = not yet
  classified); flags in their own table with a review lifecycle (raised → confirmed /
  dismissed / drafted), dismissed flags kept as history; misclassification review is a
  human act recorded on the flag row — no automatic classifier feedback loops. Config
  change re-classification is a table operation (re-run the stage).
- **Ticket 10 (defences)**: untrusted news text goes to any LLM behind datamarking +
  task isolation / instruction hierarchy (the classifier receives article text, so the
  layers apply here too, not just at the drafter).
- **Ticket 12 (corpus)**: the synthetic world registry is the source of safe test
  entities (Fairfield Civic Trust, aliases, cause terms) — classification config uses
  the same synthetic org, declared in config rather than imported from the corpus.

Scope for this session:

- Migration 003: `flags` table — article linkage, tier (`direct-mention`/`cause`),
  matched terms, verified supporting quote, review lifecycle state, timestamps.
- Classification config: the org name/aliases + cause terms declared in one config
  module (the `Source`-shape spirit — config, not code, is what changes).
- Tier 1 matcher: deterministic, exact name/alias matching over headline + body.
- Tier 2 classifier: OpenAI-compatible chat endpoint behind env config
  (`CLASSIFIER_API_BASE`/`CLASSIFIER_API_KEY`/`CLASSIFIER_MODEL`), datamarked untrusted
  payload, system-prompt task isolation; verdict + supporting quote; the quote is
  **mechanically verified** against the article text (normalised whitespace/case) — an
  unverifiable quote is a loud failure, the article stays `embedded`.
- Runner: `POST /classify/pending` — classifies every `embedded` article; concerns →
  flags raised + status `flagged`; clear → status `classified`; per-article
  transactions, idempotent re-runs, update-reset re-classify replaces unresolved
  (`raised`) flags while keeping reviewed history.
- Surface: `GET /flags` (list + review-status filter) in the fixed pipeline vocabulary;
  CLI `classify-pending` and `show-flags` as pure API clients.
- Tests: real Postgres — tier-1 direct-mention flag, clear classification, quote
  verification gate, idempotence, update-reset re-classify, flags API surface.

Out of scope: confirm/dismiss review routes (drafter slice's review packet),
similarity-floor refusals, retrieval routes, datamarking test corpus (lands with the
Tier-1 suite), scheduler.

## Resolution

Resolved 2026-12-11 (implementation session). CI-equivalent suite green locally
(91 passed against the pgvector container; ruff + mypy clean).

- **Migration 003** — `flags`: article linkage, `tier` CHECK
  (`direct-mention`/`cause`), `matched_terms`, `supporting_quote` with
  `quote_verified`, review lifecycle CHECK (`raised`/`confirmed`/`dismissed`/
  `drafted`), `raised_at`/`reviewed_at`, and UNIQUE (article, tier, quote) making
  re-runs idempotent at the storage layer.
- **Config** (`classification_config.py`) — org name/aliases + cause terms declared in
  one frozen dataclass (the `Source`-register spirit; values are the synthetic org's
  per ticket 12 — an operator changes values, never shape).
- **Tier 1** (`classifier.find_direct_mentions`) — deterministic case/whitespace-
  insensitive matching over headline + body; the quote is the sentence containing the
  first match, mechanically extracted so verification holds by construction.
- **Tier 2** (`classifier.classify_causes`) — OpenAI-compatible chat endpoint behind
  `CLASSIFIER_API_BASE`/`CLASSIFIER_API_KEY`/`CLASSIFIER_MODEL`; datamarked article
  payload + system-prompt task isolation (ticket 10's layers applied at classification);
  strict JSON parse; **mechanical quote verification** — a quote not present in the
  article is a loud `ClassifierError`, nothing stored.
- **Runner** (`classify_pipeline.py`) — `POST /classify/pending`: Tier 1 first; a
  direct mention is definitive and skips Tier 2 (so direct-mention classification
  works keyless). Per-article transactions, `classified_concerns` set, status
  advances to `flagged` (concerns) or `classified` (clear); re-classification drops
  only `raised` flags — reviewed flags survive as history (ticket 09's review
  lifecycle); failure rolls back and leaves the article `embedded`.
- **Surface** — `POST /classify/pending` + `GET /flags` (review-state filter) in the
  fixed pipeline vocabulary and shared error shape; `ClassifierError` handler returns
  a shared-shape 500 (`classification_unavailable`); CLI gains `classify-pending` and
  `show-flags`.
- **Tests** — real Postgres: tier-1 matching (name, alias, absence), verified-cause
  flag, the quote gate refusing fabricated quotes with rollback, idempotence,
  update-reset re-classify (both reviewed-flag survival and raised-flag replacement),
  HTTP surface (auth, unknown review state, keyless direct-mention end-to-end,
  classifier failure → shared-shape 500). The classifier fake patches at the HTTP
  boundary so the real verification gate always runs.

Out of scope, unchanged: review confirm/dismiss routes, similarity floors/refusals,
retrieval routes, datamarking test corpus, scheduler.
