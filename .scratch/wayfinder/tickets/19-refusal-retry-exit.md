---
Status: closed
Labels: wayfinder:task
Assignee: thaura
Blocked-by: 17-retrieval-draft-review.md
---
# Refusal rows block their own retry: the pending queue needs an exit

## Question

Found live during local end-to-end testing of the draft stage (2026-12-11,
session that resolved ticket 17's follow-ups). A flag whose draft was refused
becomes **undraftable through the API forever**. The chain, each step verified:

1. `pending_flags()` (draft stage's work queue) skips any flag with an
   unapproved draft:
   `NOT EXISTS (SELECT 1 FROM drafts d WHERE d.flag_id = f.id AND d.approved_at IS NULL)`.
2. A refusal row (`refusal_state != 'none'`, e.g. `no-retrievable-coverage`)
   is an unapproved draft row.
3. Refusal rows cannot be approved — `POST /drafts/{id}/approve` returns
   `422 refusal_not_approvable` (correct: there is no draft there to approve).
4. Therefore the refusal row blocks its own retry: the refused flag can never
   re-enter the pending queue, and review has no API act to clear it.

This contradicts ticket 17's resolution language ("the flag stays `confirmed`
— the next run retries it") for the *gate* refusal (all citations fabricated),
and contradicts the retrieval-refusal semantics: a refusal row records *why
the drafter was not invoked this time*, not a terminal state. News coverage
changes; tomorrow the same flag may have retrievable coverage or a verified
citation. Refusal must be re-triable.

## Reproduced

Local DB, live: flag 1 was `confirmed`; a refusal row
(`no-retrievable-coverage`) was inserted; `POST /draft/pending` returned
`{"flags_drafted": 0, ...}` — the flag was invisible to the queue. Deleting
the refusal row re-unblocked it. (Also demonstrated in the same session: with
no embedder configured, `POST /draft/pending` 500s loudly in the shared error
shape and the flag stays `confirmed` — the loud-failure invariant works; the
dead-end above is about *successful* refusals, not failures.)

## Deciding

- **Preferred shape (a)**: refusal rows don't count as "unapproved drafts" in
  `pending_flags()` — the `NOT EXISTS` subquery gains
  `AND d.refusal_state = 'none'`. A re-run retries refused flags naturally;
  a new refusal creates the *next version* of the refusal row (versioning
  already handles this: `UNIQUE (flag_id, version)`). Matches ticket 17's
  "the next run retries it" language and the refusal-as-history model.
  Cost: a refusal row's history is preserved per version, so repeated runs
  against a persistently-empty corpus accumulate refusal rows — acceptable
  (idempotent *re-run with no change* drafts nothing; only a re-confirmed
  flag or changed corpus produces a new version... verify this: if
  `pending_flags` no longer excludes refusal-flagged rows, does an immediate
  re-run with unchanged state produce a new refusal version every run?
  If yes, that breaks run-idempotence and needs a guard — e.g. skip if the
  *latest* version for the flag is a refusal made after the flag's
  `reviewed_at`, mirroring the other stages' update-reset pattern).
- **Alternative (b)**: an explicit `dismiss_refusal` review action on the
  flag. More moving parts; review burden for no benefit over (a).
- **Alternative (c)**: status quo, operator deletes rows by hand. Rejected —
  it's the human gate doing the machine's bookkeeping.

Also verify the interaction with `_advance_flag` (refusal advances
`confirmed → drafted`): under (a), a retried flag is `drafted` with a
refusal row — is `drafted` the right state for "no draft exists"? If not,
the refusal path should leave the flag `confirmed` (nothing to review),
which also simplifies the pending query. Decide; do not build both.

## Scope

One session: the pending-query change (plus whatever idempotence guard it
needs), the `_advance_flag` state decision, tests (refused flag is retried;
re-run with unchanged state drafts nothing; refusal versions accumulate
correctly if they do), and a wayfinder map decision line. Migration 005 and
the nullable-`chunk_id` schema fix are already on `main` — no schema work
expected here.

## Deliverable

Refused flags re-enter the draft queue on the next run; run-idempotence
holds (unchanged state drafts nothing); refusal history stays reviewable.

## Resolution

Shipped 2026-12-11 (session with Thaura). Shape (a) implemented, with the
`_advance_flag` question decided the way the ticket leaned:

- **The refusal path leaves the flag `confirmed`.** `_store_refusal` no longer
  calls `_advance_flag`: a refusal is not a draft, there is nothing to review,
  and `drafted` would be a lie. The flag staying `confirmed` is also what
  naturally re-queues it — `pending_flags()` now counts only
  `refusal_state = 'none'` drafts as blocking
  (`AND d.refusal_state = 'none'` in the NOT EXISTS).
- **Idempotence guard, decided:** an unchanged re-run does *not* mint a refusal
  version every run. `_store_refusal` skips writing when the flag's latest
  post-review row is already a refusal (`d.created_at >= coalesce(
  f.reviewed_at, '-infinity')`); a re-confirm bumps `reviewed_at` and is the
  retry trigger that mints the next version. Verified live: unchanged re-run
  → `{"refusals": 0}`; re-confirm → next `no-retrievable-coverage` version.
- **Review endpoint stamps `reviewed_at` on every review act** (previously
  only the `raised → confirmed` transition stamped it) — the re-confirm retry
  trigger depends on that stamp.
- **When coverage changes, no re-confirm is needed**: the refused flag is back
  in the queue, so a run that finds retrievable coverage drafts v(n+1) next to
  the refusal history — demonstrated live (v1 refusal → v2 draft, gate
  verified, approval recorded).

Tests: `test_refused_flag_is_retried_when_coverage_appears`,
`test_refusal_rerun_with_unchanged_state_mints_nothing`, plus the updated
`test_no_retrievable_coverage_refusal` asserting the flag stays `confirmed`.
Full suite green (101), ruff + mypy strict clean. Alternatives (b) and (c)
rejected per the ticket's analysis.

Demo artifacts: `.scratch/demo/mock_llm.py` (keyless mock embeddings+drafter
used for the live walkthrough; untracked demo helper, not part of the app).

