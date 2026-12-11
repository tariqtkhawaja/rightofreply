# Map — rightofreply: security-first skeleton

Labels: `wayfinder:map`

## Destination

A deployed API skeleton with auth, rate limiting, input validation, and documented LLM
prompt-injection defences (OWASP LLM Top 10) — the first shippable milestone — with the
phase-two pipeline decisions (ingestion, classification, RAG drafting, CLI review) mapped
so nothing on that path needs re-litigating. Success: a stranger clones the repo, follows
the README, runs it with their own API key and synthetic corpus; every draft cites its
sources; the README states plainly what the tool does, what it refuses to do (auto-send),
and the security model.

## Notes

- Domain: media-monitoring and right-of-reply drafting for advocacy organisations.
  Ingests press coverage, flags items concerning the org or its causes, drafts grounded
  responses for **human review**. Nothing is ever sent automatically.
- Stack (decided, do not re-litigate): Python, FastAPI, Postgres with pgvector,
  OpenAI-compatible hosted LLM API (key in env/secrets, never in code).
- Name is the brand: `rightofreply`. No renames.
- NewsCord (newscord.org) is a companion, not a dependency — nothing in the code touches it.
- CLI-first human review for the MVP.
- **Hard constraint**: synthetic documents and public articles only. No real member,
  activist or supporter data ever enters this repo or its commits.
- Cadence: weekend-sized sessions ~fortnightly over 2–3 months. Every ticket must be
  completable in one session.
- Skills to consult when working tickets: `/grilling` and `/domain-modeling` for HITL
  tickets; `/research` for research tickets; `/prototype` when "how should it look/behave"
  is the open question.
- Standing direction from Tariq (2026-12-10): all future commits follow best practice —
  small, focused, conventional-commit messages, tests and docs updated with behaviour,
  no secrets in code. Going forward, showcase design-systems thinking: treat the API
  surface (routes, error shapes, naming, vocabulary) as a product with one consistent
  design language, and carry that consistency into any later UI phases (tokens,
  components, shared vocabulary) rather than one-off decisions per feature.
- Standing direction from Tariq (2026-12-11): all future commits go branch-and-PR —
  no direct pushes to `main`. Branch, commit, push the branch, open a PR (this puts
  the four-job CI gate on every change); merge only when CI is green.
- Tracker conventions: see [README](README.md) in this directory.

## Decisions so far

<!-- one line per closed ticket: enough to judge relevance, then zoom the link for detail -->

- [Auth approach for the API skeleton: single-user vs multi-tenant](tickets/01-auth-scope.md) —
  single-operator bearer-token auth: static token in env/secrets (shared credential
  pattern with the LLM key), resolved through a principal seam; `Authorization: Bearer`,
  one error shape for 401 (403 reserved for future scopes); default-deny with `/health`
  the only public route; the API is the single front door and the CLI is a pure API
  client presenting the same token; TLS required when deployed; multi-org delta stated
  (principal seam grows to token → org + role, `org_id` on tenant-scoped tables) but
  deliberately not built.
- [Which news sources to ingest](tickets/07-source-selection.md) — Guardian Open
  Platform is the MVP's only source (free non-commercial tier, full text, key in
  env/secrets); sources are a uniform config-declared `Source` shape (kind, terms
  tier, attribution, cadence, retention flags) with one ingest interface and Guardian
  as adapter #1 — the per-source terms register *is* the config; retention is derived
  per source from its terms tier (Guardian: full text + URL + attribution stored,
  chunk-level embedding, citations carry URL + attribution); ingestion is a
  CLI/API-triggered incremental pull with success-only cursor advance, cadence
  declared but unscheduled until the deployment ticket decides scheduling.

- [Embedding model and pgvector configuration choice](tickets/08-embedding-choice.md) —
  `text-embedding-3-small` at full 1,536 dims (chosen on vendor-simplicity and
  stranger-clone reproducibility, not a bespoke eval; Voyage `voyage-4-lite` runner-up),
  vectors in a dedicated embeddings table keyed by chunk with per-row `model`/`dimensions`
  metadata (re-embedding is a table operation, not an ALTER), no vector index at launch —
  exact cosine search in indexable query form, HNSW as the documented upgrade path
  (IVFFlat ruled out), pgvector ≥ 0.7.0 floor, and the embedder behind env config
  (`EMBEDDING_API_BASE`/`EMBEDDING_API_KEY`/`EMBEDDING_MODEL`) so any OpenAI-compatible
  endpoint is a config change. Validation deferred to a golden retrieval check built on
  the synthetic corpus (tickets 09/11); idempotent re-embedding pinned as a requirement
  on ticket 09. Thaura recorded as a chat-LLM candidate (it has no embeddings endpoint).

- [RAG corpus design and citation attachment](tickets/11-rag-corpus-citations.md) —
  two distinct corpora from day one (news chunks = what was said; org policy/position
  docs = what the org believes, synthetic here but first-class) with a `corpus`
  discriminator on chunks; structural per-corpus chunking (headline+standfirst,
  paragraph-boundary ~300–500 words, heading-based sections for org docs) with
  citation metadata riding on every chunk; task-shaped retrieval (news top ~5 + org
  top ~3 in parallel, exact cosine, no hybrid/re-ranking at MVP — documented upgrade
  path); citations as structured data from chunk records with a mechanical validation
  gate (zero-citation drafts rejected, quoted text verified against chunks, never
  LLM-typed); "no retrieval, no draft" — mechanical similarity floors, the drafter
  LLM never invoked on empty retrieval, two distinct refusal states
  (`no-retrievable-coverage` / `no-org-position`), no uncited "draft from model
  knowledge" mode.

- [Retrieval → draft → review: the drafter slice](tickets/17-retrieval-draft-review.md) —
  the product stage shipped: confirmed flags → cited drafts via a toolless
  env-configured drafter behind datamarking, with task-shaped retrieval (news
  top 5 + org top 3, exact cosine) behind similarity floors; the citation gate
  verifies every claimed citation against its chunk (no-verified-citation
  drafts refused outright — a bug the tests caught in the first cut);
  refusal states stored as reviewable rows; the previously missing human
  review act (`POST /flags/{id}/review` confirm/dismiss) shipped in this
  slice; approval recorded per draft version; nothing sends. Pipeline now
  end-to-end: ingest → embed → classify → review → draft → approve.

- [Refusal rows block their own retry: the pending queue needs an exit](tickets/19-refusal-retry-exit.md) —
  found live testing ticket 17's follow-ups: a refusal row is an unapproved
  draft that can never be approved, so `pending_flags()` skips the refused
  flag forever and review has no API act to clear it. Shipped shape (a):
  refusal rows no longer count as blocking drafts and the refusal path leaves
  the flag `confirmed` (a refusal is not a draft — nothing to review); the
  idempotence guard skips re-minting when the flag's latest post-review row is
  already a refusal, so a re-confirm (bumping `reviewed_at`, now stamped on
  every review act) is the retry trigger, while changed coverage retries
  without one. Refusal history accumulates as reviewable versions. Closed for
  the next session.

## Open questions

- [The declared safeguards that don't fire: `no-org-position` and the LLM rate-limit class](tickets/21-org-position-refusal-and-llm-rate-limit.md) —
  found by PR #11's review while closing ticket 20: the schema admits a
  `no-org-position` refusal the pipeline never stores (news-only drafts go
  through ungrounded in org policy), and `RIGHTOFREPLY_RATE_LIMIT_LLM` is read
  but no route is in the LLM class, so every route shares the default 60/min
  bucket. Both documented honestly as inert by ticket 20's fix; this ticket
  decides per item — wire it or remove the declaration.

- [Docs: review and rewrite for clarity](tickets/20-docs-clarity-rewrite.md) —
  the README grew feature-by-feature and is structured for its author, not its
  readers; needs an audience-first rewrite (evaluator / operator / contributor)
  with every command verified as written. Includes the hosting/visibility
  decision: GitHub Pages is free only for public repos; the repo is currently
  private, so publishing to the website first needs a repo-visibility or
  external-hosting decision plus a pre-publication check.

- [NewsCord as a second source + the comparison digest](tickets/18-newscord-source-digest.md) —
  researched, not built: the terms gate is unsettled by any public document
  (site ToS §8 reserves headlines/excerpts/source material to their owners and
  no API-specific terms exist), so nothing ships until written confirmation
  from NewsCord; design answers recorded regardless — digest is
  review-packet-only (never drafter retrieval-enrichment: derived untrusted
  commentary would add injection surface and break the every-claim-cites
  gate), stories are stored as metadata with `sources[].url` as match keys
  and `sources[].text` fetch-time-only pending terms; API surface verified
  against the live OpenAPI spec.

- [Ingestion-to-classification pipeline design and failure modes](tickets/09-pipeline-design.md) —
  five linear stages (ingest → store → chunk+embed → classify → flag) with per-article
  `status` making every stage resumable; one `articles` spine table with unique-URL
  dedup and nullable `classified_concerns`, flags in their own table with review
  lifecycle; two-tier classification (deterministic direct-mention tier + LLM cause
  tier returning verdict + supporting quote — no sentiment/stance scoring); failure
  modes handled by success-only cursors, newer-timestamp updates resetting status, and
  confirm/dismiss recorded on flags (event-level dedup and classifier feedback loops
  documented as non-goals); stage runners live behind the API per ticket 01's
  front-door invariant, CLI as pure client, no scheduler until ticket 02; first
  session's slice is Guardian ingest→store, testable without an LLM key. NewsCord
  stays companion-only.

- [Embedding model options and pgvector configuration](tickets/05-embedding-options.md) —
  all candidates are OpenAI-compatible and cheap at this scale; token price is a
  non-issue, so quality and operational fit decide; HNSW (or no index at all) over
  IVFFlat; 2,000-dim index limit and fixed column dims shape the schema. Findings:
  `docs/research/embedding-options.md` on branch `research/embedding-options`.
- [Prompt-injection defence landscape for untrusted news text](tickets/06-injection-research.md) —
  OWASP 2025 keeps injection at LLM01 with seven named mitigations; spotlighting/datamarking
  (~50%→<3% attack success) and instruction hierarchies are the evidenced layers, and the
  toolless-drafter + human-approval-gate design already breaks the "lethal trifecta";
  testing via BIPIA-style synthetic corpora in a per-PR CI gate. Findings:
  `docs/research/injection-defences.md` on branch `research/injection-defences`.
- [Ingestion legal and technical constraints: RSS vs scraping](tickets/04-ingestion-legal.md) —
  RSS-first, scraping-last is the legally and operationally safer posture (major UK outlets
  forbid crawling); terms differ sharply per source (Guardian Open Platform API tier is the
  stand-out; Reuters/PA have no public feeds); NLA v Meltwater rules out commercial media
  monitoring; fair dealing covers RoR quoting narrowly but not long-term full-text
  storage. Findings: `docs/research/ingestion-legal.md` on branch
  `research/ingestion-legal`, merged to `main`.

- [Deployment target and CI for the skeleton](tickets/02-deployment-ci.md) —
  Railway (app) + Railway Postgres (pgvector pre-enabled, ~$5/mo) as the one-platform
  PaaS choice: deploy-from-git, no VPS ops burden; runner-ups Fly+Neon and Supabase
  recorded with reasons. GitHub Actions per-PR CI with four jobs — ruff, mypy, unit +
  integration tests against a real `pgvector/pgvector:pg16` service container (fakes
  would test a fiction given tickets 09/11's mechanical gates), and the injection
  synthetic-corpus suite as a required hermetic job per ticket 06. Deploy automation,
  coverage gates, scanners explicitly out of scope for minimum CI.

- [API skeleton security components: rate limiting and input validation](tickets/03-security-components.md) —
  pydantic v2 via FastAPI's built-in validation, nothing extra: strict models
  (`extra="forbid"`), bounded fields in the models, `response_model` on every route, one
  shared error shape extending ticket 01's 401 vocabulary across 401/403/422/429. Rate
  limiting in-app, per-route, bearer-token-keyed token bucket with differentiated limits
  (low default, tight caps on LLM-touching routes) — bounding metered LLM spend, not DDoS
  (Railway's edge job); in-memory counters, limits in env, 429s in the shared shape.
  README security model gets claim+mechanism+limitation entries; validation framed as
  perimeter, not injection defence, with a pointer to ticket 10's separate defences
  section.

- [Prompt-injection defence strategy and its tests](tickets/10-injection-strategy.md) —
  five runtime layers: datamarking of untrusted news text (over forgeable delimiting,
  per Microsoft's ASR evidence), task isolation + instruction hierarchy in the system
  prompt, toolless drafter named as the structural least-privilege control, output
  validation (schema + ticket 11's mechanical citation gate + no verbatim untrusted
  phrasing), and the unconditional human-approval gate armed with a grounded review
  packet (citations + groundedness summary; decisions recorded per draft version).
  ML ingestion classifier deferred as documented upgrade path. Tests: two-tier committed
  pytest corpus in BIPIA shape (synthetic article × payload families × 3 positions) —
  Tier 1 keyless per-PR hermetic gate, Tier 2 scheduled LLM-backed scan on a pinned
  snapshot measuring both ASR and over-refusal, failures harvested into the regression
  corpus; no Promptfoo/garak at MVP. README security model: OWASP mapping, lethal-trifecta
  framing, perimeter/pipeline split, honest limitations.

- [Synthetic corpus design](tickets/12-synthetic-corpus.md) — a committed, seeded, keyless
  generator whose output is also committed (CI drift-guard: regeneration must be
  byte-identical), anchored on one named synthetic org — **Fairfield Civic Trust** — with
  every entity drawn from a checked-in `synthetic_world.py` registry (fictional outlets,
  bylines, towns; no real names possible by construction, since generation fails on any
  entity outside the registry). Three slices: the org policy/position corpus (ticket 11's
  second corpus, with near-miss and thin sections exercising similarity floors and the
  `no-org-position` refusal); ~30 benign classification/RAG articles covering both
  classification tiers, negatives, near-misses, syndicated-duplicate/update pairs, and a
  golden-retrieval subset (ticket 08's deferred validation lands here); and the injection
  suite — ~12 payload families × 3 positions composed combinatorially over benign
  articles (~1,400–1,500 cases, each payload paired with a deterministic assertion,
  including datamark forgery and citation-fabrication families specific to tickets 10/11's
  defences; regression entries harvested from Tier-2 scans land here). Tier-1 per-PR gate
  runs a ~50–80-case hermetic slice; Tier-2 scheduled scan runs the full matrix on a
  pinned model. Honesty is enforced by three CI checks: registry allowlist, visible
  synthetic framing, byte-identical drift guard.

- [Classify + flag: third pipeline slice](tickets/16-classify-flag.md) —
  shipped ticket 09's session 3: migration 003 `flags` table with review lifecycle
  (raised → confirmed/dismissed/drafted, reviewed flags survive re-classification);
  two-tier classification — Tier 1 deterministic name/alias matching (keyless, quote
  mechanically extracted) and Tier 2 env-configured OpenAI-compatible LLM behind
  datamarking + task isolation with a mechanical quote-verification gate (fabricated
  quote = loud rollback); `POST /classify/pending` + `GET /flags` + CLI
  `classify-pending`/`show-flags` in the fixed vocabulary; per-article transactions,
  idempotent re-runs, update-reset re-classify.

- [Chunk + embed: second pipeline slice](tickets/15-chunk-embed.md) —
  shipped ticket 09's session 2: migration 002 with `chunks` (corpus discriminator,
  news/org exclusivity, citation metadata on every chunk) and `embeddings`
  (vector(1536), per-row model/dimensions — re-embedding is a table operation);
  structural news chunking (headline lead + paragraph-boundary 300–500 words, no
  paragraph ever split; org-chunker body deferred to the drafter slice); env-configured
  OpenAI-compatible embedder; `POST /embed/pending` + CLI `embed-pending` in the fixed
  vocabulary; per-article transactions, idempotent re-runs, update-reset re-chunk,
  loud rollback. CI-verified exact-cosine retrieval via a deterministic fake embedder.

- [Guardian ingest → store: first pipeline slice](tickets/14-guardian-ingest-store.md) —
  shipped ticket 09's first session slice: psycopg 3 with per-operation transactional
  `connect()`, minimal versioned-SQL migrations (no alembic at MVP), `articles` spine +
  `ingestion_cursors` (missing row = unknown coverage), ticket-07 `Source` register with
  `SourceClient` protocol and Guardian Open Platform adapter #1 (date-granular
  `from-date` cursor, non-storable articles skipped not husked), idempotent store (new
  URL inserts / newer `updated_at` resets status / unchanged is a no-op), success-only
  cursor advance with loud failures, `POST /ingest/run` + `GET /articles` in the shared
  error vocabulary behind the ticket-01 boundary, CLI as pure API client. Real-Postgres
  test suite skipped locally, required in CI. Chunk+embed is session 2.

- [README security-model wording + stranger-clone walkthrough](tickets/13-readme-security-model.md) —
  became an implementation session: the walkthrough exposed an empty repo, so the
  skeleton shipped with its README. FastAPI default-deny boundary (public allowlist =
  /health only), principal seam with constant-time compare, one shared error shape
  across 401/404/422/429, pydantic v2 strict validation with response_model everywhere,
  per-route token-bucket rate limiting with env limits; seeded corpus generator with
  committed output and CI drift guard (three slices, 252 composed attack cases); CI
  four-job workflow; README security model as claim+mechanism+limitation with
  perimeter/pipeline split, OWASP mapping, lethal-trifecta framing, no-auto-send as
  load-bearing. Stranger-clone walkthrough passed end-to-end in a fresh clone.

## Not yet specified

- **Later phases — mapped, not started**: web review dashboard; email/Slack delivery of
  drafts; multi-org support. Each hangs on skeleton decisions (especially auth) — graduate
  them once those land. None may begin before the skeleton milestone ships.

## Out of scope

- **Any auto-send functionality.** The tool refuses to send; human approval is the product.
- **Real member, activist or supporter data** in any form — hard constraint, not a preference.
- **NewsCord integration.** Companion positioning only; no code touches it.

## Ticket 21 decision

Require both news and policy retrieval before drafting. Record missing policy
as `no-org-position` so reviewers can see what is missing. Give each of the
three model routes its own LLM rate limit. The limit counts requests, including
runs with refusals, while retrieval refusals save drafter calls.
