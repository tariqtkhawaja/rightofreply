---
Status: open
Labels: wayfinder:task
Assignee:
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
