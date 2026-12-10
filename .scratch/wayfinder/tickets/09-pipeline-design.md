---
Status: closed
Labels: wayfinder:grilling
Assignee: tariq + Thaura (session 2026-12-10)
Blocked-by: 07-source-selection.md, 08-embedding-choice.md
---
# Ingestion-to-classification pipeline design and failure modes

## Question

Design the pipeline from ingested coverage to flagged items: stages, state stored per
article, what "concerns the organisation or its causes" means operationally for
classification, and — the heart of the ticket — the failure modes and their handling
(duplicate/updated articles, misclassification, feed outages, partial ingestion).
Size the answer so the whole pipeline is buildable across a few weekend sessions, with
the first session's slice identifiable. A /prototype may be used if a concrete pipeline
sketch would raise the discussion; the decision itself is this ticket's product.

## Prior art

- **Hermes agent ecosystem** (`NousResearch/hermes-agent`, MIT) — its ingestion plugins
  ("Super Vault", competitor-news-monitor skill) model three disciplines worth
  considering here: cutoffs advance only on success (a failed source records "unknown
  coverage", never "no news"); deduplication by underlying *event*, collapsing
  syndicated/rewritten coverage rather than deduping by URL; and one shared scan
  pipeline so every source type gets identical metadata, dedup, and storage treatment.
  Relevant as patterns for this ticket's failure-mode design — not as a dependency
  (general agent runtime; adopting it would put a tool-using agent in front of
  untrusted news text and expand the attack surface rightofreply's design removes).

## Resolution

Resolved 2026-12-10 with Tariq (grilling session). Decision: **five linear stages with
per-article state; two-tier classification; every failure resumable; stages behind the
API.**

- **Stages** — Ingest → Store (normalize) → Chunk+Embed → Classify → Flag. Each stage a
  separate, re-runnable runner; per-article `status` (`ingested → stored → embedded →
  classified → flagged`) makes every stage resumable for anything behind the frontier.
- **State** — one `articles` table as the pipeline spine: source identity
  (`source_id`, unique `url`, `published_at`, `attribution`), content (`headline`,
  `body_text`), pipeline state (`status`, nullable `classified_concerns` — null means
  not-yet-classified, distinct from false), operational timestamps. Chunks and
  embeddings in their own tables keyed to `article_id` (per ticket 08). Flags are a
  separate `flags` table with their own lifecycle (raised → reviewed →
  dismissed/drafted) — not a boolean on the article.
- **Classification ("concerns the organisation or its causes")** — two tiers,
  config-declared in the spirit of the `Source` shape: Tier 1 direct mentions (exact
  name/alias matching, deterministic, no LLM); Tier 2 causes (config-declared cause
  terms and seed entities → LLM classifier returns verdict + **supporting quote** from
  the article, so every flag carries reviewable evidence). Stored as
  `classified_concerns` + reasons, so re-classification on config change is a table
  operation. No sentiment/stance/urgency scoring — that judgement is the human's, and
  it would expand the LLM's role before ticket 10's defences exist.
- **Failure modes** — duplicates/updates: same URL + newer updated-timestamp updates
  the row and resets status to `stored`; unchanged timestamp is a no-op; event-level
  dedup across syndicated URLs is a **documented non-goal for MVP** (Hermes pattern
  noted for later). Outages: cursors advance on success only (per ticket 07); failed
  pulls log loudly and record unknown coverage — never a synthesized "all clear";
  retry/scheduling deferred to ticket 02. Partial ingestion: cursor advances to the
  last fully-processed item; partial pages re-pull and dedupe; mid-stage deaths resume
  from `status`. Misclassification: review = confirm or dismiss, both recorded on the
  flag row; dismissed flags kept as history; automatic classifier feedback loops are a
  documented non-goal. Unifying invariant: every failure leaves state saying what
  happened, and re-running any stage is always safe.
- **NewsCord** — stays a companion, not a dependency (map constraint): not a pipeline
  source in the MVP; Tariq may consult it manually as a human side-channel; if coverage
  gaps prove real, a future research ticket on NewsCord-as-second-source rides the
  config-declared `Source` adapter seam.
- **First session slice** — Ingest → Store end-to-end for the Guardian only: API pull,
  article rows, URL dedup, success-only cursor, CLI commands to drive and inspect
  (`ingest`, `show-articles`). Chosen because it's testable without an LLM key and
  exercises the storage-side failure modes. Session 2 = chunk+embed; session 3 =
  classify+flag.
- **Entry point** — stage runners live behind the API (honouring ticket 01's
  single-front-door invariant): pipeline surface designed as one vocabulary
  (`POST /ingest/run`, `POST /embed/pending`, `POST /classify/pending`,
  `GET /articles`, `GET /flags`), ticket-01 error shape throughout, CLI as pure API
  client. **No scheduler in the MVP** — cadence stays declared-but-unscheduled until
  ticket 02 decides how anything triggers.
