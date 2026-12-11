---
Status: closed
Labels: wayfinder:grilling
Assignee: thaura (session 2026-12-11)
Blocked-by: 01-auth-scope.md, 02-deployment-ci.md, 03-security-components.md, 09-pipeline-design.md, 10-injection-strategy.md, 11-rag-corpus-citations.md, 12-synthetic-corpus.md
---
# README security-model wording and the stranger-clone walkthrough

## Question

The final assembly check for the skeleton milestone. All security-model *content* is now
decided (tickets 01, 02, 03, 10; corpus honesty via 12), but nothing has written the
README. Decide: the README's structure and the exact wording posture for the headline
security-model section (claim+mechanism+limitation per ticket 03; the layer stack,
OWASP mapping, lethal-trifecta framing, perimeter/pipeline split, and honest limitations
per ticket 10; auth posture per ticket 01; deployment/CI story per ticket 02); what the
tool states it does and refuses to do (auto-send never); and the walkthrough proving a
stranger can clone the repo, follow the README, run it with their own API key and the
synthetic corpus, and see every draft cite its sources — fixing whatever gaps the
walkthrough exposes.

## Resolution

Resolved 2026-12-11 with Tariq. Decision: **build the skeleton + README together** — the
walkthrough exposed that the repo had no code at all, so the "wording" ticket became the
implementation session. Shipped in the same session:

- **Skeleton code** (`src/rightofreply/`): FastAPI app factory with the default-deny
  boundary applied once (public allowlist = `/health` only); principal seam with
  constant-time compare and an `AuthResult` type; shared error vocabulary across
  401/404/422/429; pydantic v2 strict validation (`extra="forbid"`, bounded fields);
  `response_model` on every route; per-route bearer-token-keyed token-bucket rate
  limiting with env-configured limits (`RateLimit` type, LLM-route split declared);
  `/whoami` and `/echo` as the two authenticated routes exercising the surface.
- **Corpus generator** (`src/corpus/`): seeded keyless generator + committed output with
  CI drift guard (`python -m corpus.generator --check`); world registry anchored on
  Fairfield Civic Trust; three slices with real coverage (12 articles across 8 coverage
  classes; org docs with near-miss and thin sections; 252 composed attack cases =
  7 payload families x 3 positions x 12 articles, each case carrying its assertion and
  composed text).
- **CI**: four jobs per ticket 02 (ruff, mypy, pytest against `pgvector/pgvector:pg16`,
  corpus-integrity).
- **README**: security model as claim+mechanism+limitation tables; perimeter section
  visibly separate from the six-layer pipeline defence stack with OWASP mapping;
  lethal-trifecta framing; the no-auto-send refusal stated as load-bearing; deployment
  (Railway), CI shape, synthetic-data constraint; quick start with env-sourced
  credentials.
- **Walkthrough passed**: fresh clone -> `pip install '.[dev]'` -> uvicorn -> `/health`
  public, 401s in the shared shape, `/whoami` and `/echo` with the token, strict
  validation 422s, corpus drift check, full test suite green. One bug found and fixed
  (corpus dir resolved from install path, now cwd).

Deliberately deferred with the pipeline sessions: assertion *checkers* for the attack
cases (they evaluate drafts, which don't exist yet), the remaining ~5 payload families,
duplicate-pair/update handling wired into pipeline behaviour, and the golden-retrieval
subset's role once embeddings land. Reviewed via two-axis code review; findings fixed or
noted in the review-fix commit.
