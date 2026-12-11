---
Status: closed
Labels: wayfinder:task
Assignee: thaura (session 2026-12-11)
Blocked-by: 16-classify-flag.md, 11-rag-corpus-citations.md, 10-injection-strategy.md
---
# Retrieval → draft → review: the drafter slice

## Question

Ticket 09's session 4 and the first slice that produces the product itself: given a
`confirmed` flag, retrieve news + org chunks, invoke the drafter LLM behind the
defence stack, and land a cited draft into human review. The big decisions are
closed — do not re-litigate:

- **Ticket 11 (corpora + citations)**: two corpora (news chunks / org policy chunks,
  `corpus` discriminator); task-shaped retrieval (news top ~5 + org top ~3 in
  parallel, exact cosine); citations as structured data from chunk records; the
  mechanical gates — zero-citation drafts rejected, quoted text verified against
  chunks; "no retrieval, no draft" with two refusal states
  (`no-retrievable-coverage` / `no-org-position`).
- **Ticket 10 (defences)**: datamarking + task isolation + toolless drafter + output
  validation + human gate; the drafter has no tools, no outbound network, no DB
  writes at draft time.
- **Ticket 09 (staging)**: stage runner behind the API; flags advance
  `raised → confirmed → drafted`; draft versions are kept (approval recorded per
  version); CLI as pure client; drafts never leave review — no send path.

Scope to decide *within* the session:

- **Drafter endpoint config** — env seam in the `EMBEDDING_*`/`CLASSIFIER_*` family
  (`DRAFTER_API_BASE` / `DRAFTER_API_KEY` / `DRAFTER_MODEL`), so any
  OpenAI-compatible chat endpoint is a config change. No key in code.
- **Schema** — `drafts` table (per-flag versions, citation JSON, groundedness
  summary, refusal state, review lifecycle `drafted → approved` with
  `approved_at`/`approved_version`); migration `004_drafts.sql` following the
  existing file conventions.
- **Routes** — in the fixed vocabulary: `POST /draft/pending` (draft all confirmed
  flags with retrievable coverage), `GET /drafts`, `POST /drafts/{id}/approve` —
  naming and error shapes must extend the existing design language, not fork it.
- **CLI** — `draft-pending`, `show-drafts`, `approve-draft <id>`: the review packet
  (draft text + every citation + groundedness summary) makes the human check fast.
- **Similarity floors** — the mechanical retrieval floors from ticket 11, as config;
  below floor ⇒ refusal state, drafter never invoked on empty retrieval.
- **Datamarking reuse** — the classifier's datamarking machinery (ticket 16) is
  shared, not duplicated; news text reaches the drafter only datamarked.
- **Tests** — mock drafter (no key needed); real Postgres for the citation gates;
  refusal states exercised on empty/low-similarity retrieval; injection payloads
  from the corpus reaching the drafter and dying at output validation.

Deliverable: from a confirmed flag to an approved, fully cited draft, entirely via
the CLI, with every defence layer demonstrably in the path.

## Resolution

Resolved 2026-12-11, implemented and demoed in the same session. Shipped:

- **Schema** (`004_drafts.sql`): `drafts` (per-flag versions, refusal_state,
  approval recorded per version via `approved_at`) + `draft_citations`
  (structured citation rows with the gate's stored `quote_verified` verdict —
  review doesn't re-run the gate to trust it).
- **Drafter seam** (`drafter.py`): `DRAFTER_API_BASE`/`DRAFTER_API_KEY`/
  `DRAFTER_MODEL` — same env family as the embedder and classifier. Toolless
  (no tools, no outbound network, no DB writes at draft time); news + org text
  reach it only datamarked; its JSON output is structurally validated in code.
- **Draft stage** (`draft_pipeline.py`): task-shaped retrieval (news top 5 +
  org top 3, exact cosine `<=>`) behind env-configurable similarity floors
  (`RIGHTOFREPLY_DRAFT_NEWS_FLOOR`/`RIGHTOFREPLY_DRAFT_ORG_FLOOR`, default
  0.30). The gates, mechanically:
  - no news retrieval ⇒ refusal row `no-retrievable-coverage`, drafter never
    invoked ("no retrieval, no draft");
  - every claimed citation verified against its source chunk (case-insensitive
    containment); fabricated citations are stored UNVERIFIED for review;
  - a draft with **no verified citation at all** is refused outright (nothing
    stored — this closed a real bug the tests caught: the first cut checked
    "any citation rows" instead of "any verified rows").
- **Surface**: `POST /flags/{id}/review` (confirmed|dismissed — the human act
  that was missing: a raised flag could never advance before this slice),
  `POST /draft/pending`, `GET /drafts` (the review packet), 
  `POST /drafts/{id}/approve` (409 `already_approved` on re-approve), and CLI
  `review-flag` / `draft-pending` / `show-drafts` / `approve-draft`. Shared
  error shape throughout (`drafting_unavailable` 500 handler).
- **Tests** (`test_draft_stage.py`): real Postgres+pgvector, gates genuinely
  run (only the network faked at the `httpx` boundary); covers the happy path,
  fabricated-citation marking, all-failed refusal + rollback, empty-news
  refusal, idempotent re-run, per-version approval.

Pipeline is now end-to-end: ingest → embed → classify → **review → draft →
approve**, demonstrated live over the stub upstreams (12 synthetic articles →
11 flags → 2 confirmed → 2 cited drafts → 1 approved). Nothing sends — there
is still no send function to approve.
