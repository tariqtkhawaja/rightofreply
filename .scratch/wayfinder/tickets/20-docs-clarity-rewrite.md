---
Status: closed
Labels: wayfinder:task
Assignee: thaura
---
# Docs: review and rewrite for clarity

## Question

The README grew feature-by-feature as tickets shipped. It is accurate, but it is
structured for the person who wrote it, not for its readers. Review and redo the
docs so each audience gets a clear path, with every command verified as written.

The map's destination names the test: "a stranger clones the repo, follows the
README, runs it with their own API key and synthetic corpus; every draft cites
its sources; the README states plainly what the tool does, what it refuses to do
(auto-send), and the security model." The docs must be judged against that
sentence, not against "is everything mentioned".

## Audiences

1. **The evaluator** — a stranger (potential user, collaborator, employer):
   what is this, can I trust it, can I see it work in five minutes?
2. **The operator** — whoever deploys and runs it: env vars, deployment steps,
   secrets, day-to-day pipeline operation, what the refusal states mean.
3. **The contributor** — repo layout, tests, CI jobs, conventions
   (`.scratch/wayfinder/` already covers decisions; the contributor path can
   point at it).

## Known gaps (found while closing ticket 19, 2026-12-11)

- **The quick start assumes keys.** There is no keyless path in the docs even
  though the test suite is keyless — a stranger cannot run the pipeline
  end-to-end without first buying an OpenAI key and applying for a Guardian
  key. A keyless walkthrough (deterministic/mock providers; the ticket-19
  session built exactly such a stub for its live demo) would make the
  stranger-clone destination actually reachable.
- **Env vars are scattered through prose** (`RIGHTOFREPLY_*`, `EMBEDDING_*`,
  `CLASSIFIER_*`, `DRAFTER_*`, `GUARDIAN_API_KEY`, rate limits, similarity
  floors). Needed: one env-var register table — name, purpose, default,
  required-when.
- **The draft/review stage is undocumented.** Refusal states
  (`no-retrievable-coverage` / `no-org-position`), the versioning model, the
  retry trigger (re-confirm; ticket 19), and `refusal_not_approvable` semantics
  appear nowhere in the README.
- **No API reference table** — routes, methods, purpose, rate-limit class in
  one place.
- **Deployment is one paragraph.** An operator needs the actual steps,
  including where migrations run and how secrets map to the env register.
- **No glossary** of the fixed vocabulary (flag, draft, refusal, cursor,
  source, review act).

## Deciding

- **Where do published docs live?** README-only (GitHub renders it) vs a
  GitHub Pages docs site vs republishing on Tariq's website. This decision
  gates the rewrite's structure (one file vs many) and must be recorded in the
  map. Facts gathered when this ticket was opened:
  - GitHub Pages is free **only for public repos** (private-repo Pages needs
    GitHub Pro).
  - Netlify / Cloudflare Pages free tiers can deploy a public docs site from a
    private repo — docs public, code private.
  - The repo currently is **private**, so a website link to it is useless to
    visitors until it goes public. Making it public is itself a decision
    requiring a pre-publication check: secrets scan (none in code — env-only
    by standing direction), synthetic-data constraint re-verified, and a
    decision on whether `.scratch/wayfinder/` ships or is excluded.
- **A hosted live demo is optional, not a prerequisite.** It needs
  Postgres+pgvector and LLM keys, so "free" is not really on offer for a real
  one (Railway ≈ $5/mo; Neon free Postgres + a free app tier is the closest
  free-ish path, with a mock-provider config to avoid LLM spend). Decide
  explicitly whether the website links a live instance or the docs + repo are
  the demo.

## Scope

One session: audience-first restructure, env-var register, API reference
table, keyless walkthrough, draft-stage documentation (refusal / retry /
version semantics), deployment steps, glossary. Docs live or die by being
followable: **every command in the new docs must be run as written during the
session** (the ticket-13 walkthrough standard). Doc-hosting decision recorded
in the map.

## Deliverable

A stranger who has never seen the repo can, from the docs alone: know what the
tool does and refuses to do, run it end-to-end without keys, and deploy it
with keys. An operator can deploy without reading source code. The hosting/
visibility decision is in the map, and any pre-publication checklist it
requires is written down.

## Resolution

Shipped in PR #11 (merged 2026-12-11, commit `0592e5a`); review findings fixed
in `2c048c3`:

- **Structure**: audience-first README (evaluator → operator → contributor);
  "Is this for you?" positioning first; glossary of the fixed vocabulary;
  refusals-and-retries documented; API reference table; one env-var register
  (name, purpose, default, required-when); deployment steps; repository layout.
- **Keyless five-minute tour**: committed mock provider (`scripts/mock_llm.py`,
  promoted from ticket 19's demo stub) stands in for the embedder and drafter —
  only Postgres+pgvector needed. Every command in the tour run as written
  (ticket-13 standard) against a fresh pgvector container.
- **Hosting/visibility**: deliberately *not* decided in the rewrite — the
  restructure works regardless. It needs Tariq's call (GitHub Pages needs a
  public repo or Pro; Netlify/CF Pages can host public docs from this private
  repo; live demo is optional, ≈$5/mo at cheapest with keys). Still open —
  tracked in the map's open questions until decided.
- **Follow-on found by the review**: the rewrite honestly documented two
  declared-but-inert safeguards, which became ticket 21 (closed in PR #12).
