---
Status: closed
Labels: wayfinder:task
Assignee: thaura
Blocked-by: 20-docs-clarity-rewrite.md
---
# The declared safeguards that don't fire: `no-org-position` and the LLM rate-limit class

## Question

The PR #11 review (2026-12-11, private static review against
`0592e5a`) surfaced two safeguards the code declares but never exercises. Both
were documented as working until the review; the docs now say they are not
(ticket 20's fix commit `2c048c3`). Declared-but-inert is worse than
undeclared: a reader of the schema or the env register reasonably concludes the
protection exists. Decide, per item, whether to wire it or remove the
declaration — and record why.

### Gap 1 — `no-org-position` is reserved but never written

The migration's CHECK constraint (`migrations/004_drafts.sql`) admits
`no-org-position` and the vocabulary is documented as one of the draft stage's
two retrieval refusals, but the pipeline never stores it. `_draft_flag`
(`draft_pipeline.py`) retrieves news and org chunks independently, refuses only
when `news` is empty (`no-retrievable-coverage`), and otherwise invokes the
drafter with `news + org` — **even when `org` is empty**. Consequences:

- A draft grounded only in news coverage can be produced, stored, and approved
  with zero org-policy grounding. Ticket 11's design language treats the org
  corpus as the policy-position grounding for a right of reply; this path
  silently waives that.
- The refusal exists precisely for this case ("news coverage exists, but
  nothing in the org's policy corpus grounds a response") and would fire
  constantly if wired as designed — the committed synthetic corpus is
  deliberately thin so that this path "must hit something real"
  (`corpus/generator.py:140`), suggesting the design intended it to be live.

### Gap 2 — the LLM rate-limit class has no members

`_limit_for_route` (`ratelimit.py`) reads `RIGHTOFREPLY_RATE_LIMIT_LLM`
(default 10/min) but `llm_routes: frozenset[str] = frozenset()` is empty, so
every route — including the LLM-touching ones (`/embed/pending`,
`/classify/pending`, `/draft/pending`) — uses the default bucket (60/min). The
split was declared "so the split exists before the pipeline routes arrive"
(the routes have since arrived; the split never did). Ticket 03's perimeter
claim "LLM-touching routes are capped separately" is therefore false today.
The security-model table and the env register now say so honestly — but an
unwired cap is not a cap.

## Deciding

**Gap 1 — three shapes:**

- **(a) Wire the refusal as designed**: `org` empty (or all-below-floor) after
  retrieval ⇒ store `no-org-position`, don't invoke the drafter. Symmetric
  with `no-retrievable-coverage`, reuses the ticket-19 refusal machinery
  verbatim (flag stays `confirmed`, re-confirm is the retry trigger,
  idempotence guard applies). Cost: honest but churning — flags on articles
  unrelated to any org policy document refuse until the corpus grows, and
  review must re-confirm to retry. Note the corpus was *built* for this:
  generator.py's comment says the refusal path "must hit something real".
- **(b) Soften to a marked outcome**: draft anyway, but store the draft with
  all-org-zero grounding visibly recorded (e.g. a per-draft flag or a
  `grounding: news-only` marker in the review packet), so approval is
  informed. Keeps throughput; moves the judgement to the human gate, where it
  arguably belongs — the operator is already the policy-grounding judge per
  the docs' current wording.
- **(c) Remove the declaration**: drop `no-org-position` from the CHECK
  constraint and the docs. Honest but throws away designed vocabulary the
  corpus was shaped around.

**Gap 2 — two shapes:**

- **(a) Wire the class**: enumerate the LLM-touching routes
  (`/embed/pending`, `/classify/pending`, `/draft/pending` — confirm the exact
  set from `app.py` and ticket 03's intent) in `llm_routes`. Verify the
  token-bucket keyed on `(route, token, limit)` means a route's limit change
  after restart is a new bucket, not a stale one. Tests: an 11th request
  inside a minute 429s in the shared error shape; a default-class route still
  passes at 10/min.
- **(b) Remove the knob**: delete `RIGHTOFREPLY_RATE_LIMIT_LLM`, the
  `llm` branch, and the register row; amend the security-model claim to
  "default cap on all routes" until a split is needed. Simpler, but re-opens
  the gap if metered LLM spend needs bounding later (the split's whole
  purpose).

Interaction to check if both (a)s ship: the refusal path means fewer drafter
invocations, not more — the LLM cap bounds per-route request rate, not
refusals; no conflict expected, but write the sentence.

Also decide whether the resolution updates the docs claims in the same
commit (the current "not wired" language was written by ticket 20's fix and
must not survive a wiring change — stale honesty is the same lie).

## Scope

One session: both decisions recorded; implementation per decision (the
`(a)`+`(a)` path is expected to be small — a retrieval branch and a route
list); tests covering the wired behaviours (refusal stored and retried per
ticket 19's machinery; 429 on the LLM class; default class unaffected);
README claims updated to match the new reality; map decision line.

## Deliverable

No declared-but-inert safeguards remain: every refusal state in the schema is
written by the pipeline or removed from it, and every rate-limit variable in
the register has an effect. The security model's perimeter table is true as
stated.

## Resolution

Shipped in PR #12 (merged 2026-12-11), both gaps resolved with option (a) —
wire the safeguard:

- **Gap 1 (a)**: `_draft_flag` retrieves news and org independently and refuses
  before invoking the drafter when either is empty — `no-retrievable-coverage`
  when news is empty, `no-org-position` when news cleared the floor but no org
  chunk did. Both ride ticket 19's refusal machinery unchanged (flag stays
  `confirmed`, idempotence guard on unchanged state, re-confirm or changed
  coverage retries).
- **Prerequisite found during implementation**: preserving `no-org-position`
  as a live refusal made cited-evidence preservation mandatory — migration 006
  adds `chunks.archived`; re-embedding an updated article archives cited chunks
  (excluded from future retrieval) instead of deleting them, so approved drafts
  keep their evidence. Citation verification is scoped to the chunks supplied
  for the request, closing the cross-request citation hole.
- **Gap 2 (a)**: `LLM_ROUTES` enumerates `/embed/pending`, `/classify/pending`
  and `/draft/pending`; each gets its own token bucket at
  `RIGHTOFREPLY_RATE_LIMIT_LLM` (default 10/min). Bucket keying on
  (route, token, limit) makes a limit change a new bucket after restart.
- **Interaction sentence (as the ticket asked)**: refusals mean fewer drafter
  invocations, not more; the LLM cap counts requests — including refusal-only
  runs — so the two safeguards bound different things and do not conflict.
- **Docs updated in the same PR**: ticket 20's honest "not wired" language was
  superseded; stale honesty did not survive the wiring change.
- **Verification**: 105 tests (new: policy-floor refusal + retry, archived
  evidence history, per-flag empty-citation refusal, per-route LLM 429),
  ruff + strict mypy + corpus drift clean, README demo re-run on a fresh DB
  with mock providers. Local gate-refusal note: it remains the one
  refusal-shaped outcome with no reviewable row (unchanged by this ticket).
