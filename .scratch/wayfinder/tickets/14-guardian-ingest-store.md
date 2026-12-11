---
Status: closed
Labels: wayfinder:task
Assignee: thaura (session 2026-12-11)
Blocked-by: 07-source-selection.md, 09-pipeline-design.md
---
# Guardian ingest → store: first pipeline slice

## Question

Ticket 09's resolution names the first implementation session: **Ingest → Store
end-to-end for the Guardian only** — API pull, article rows, URL dedup, success-only
cursor, and CLI commands to drive and inspect. Nothing before this session exists:
the repo has the API skeleton (auth, rate limiting, error shape) and the synthetic
corpus, but no database layer, no source adapter, no pipeline. Build the slice.

Scope to decide *within* the session (the big questions are already closed by tickets
07/08/09 — do not re-litigate):

- **DB access layer** — driver (psycopg 3 vs asyncpg), connection management, and how
  migrations ship for the MVP (alembic vs a minimal versioned-SQL runner). Postgres +
  pgvector is fixed (ticket 02's CI already tests against the real container).
- **Schema for the spine** — the `articles` table per ticket 09 (source identity,
  content, `status`, nullable `classified_concerns`) plus wherever the per-source
  ingestion cursor lives. Embeddings/chunks/flags tables are NOT in this slice.
- **Guardian adapter** — the first `Source` shape implementation (ticket 07): Open
  Platform content API, cursor semantics (`from-date`), fields pulled, attribution
  stored per the terms register.
- **Failure semantics** — exactly as ticket 09 decided: success-only cursor advance,
  same-URL + newer updated-timestamp updates the row and resets status to `stored`,
  unchanged timestamp is a no-op, failed pulls log loudly and record unknown coverage
  (never a synthesized "all clear"), re-running ingest is always safe.
- **API surface** — ticket 09's fixed vocabulary: `POST /ingest/run`, `GET /articles`,
  ticket-01 auth + ticket-03 error shape throughout. CLI (`ingest`, `show-articles`)
  as a pure API client.

Out of scope: chunk+embed (session 2), classify+flag (session 3), any scheduler, any
LLM call. The slice must be testable with no LLM key and no Guardian key (mock
transport for the client; real Postgres for the storage tests, skipped locally when
no DB is reachable — CI always has one).

## Resolution

Resolved 2026-12-11 (implementation session). The slice shipped as three commits:
deps → pipeline core → API/CLI surface.

- **DB access** — psycopg 3 (sync), one connection per operation via a
  `connect()` context manager (one transaction each: commit on success, rollback
  on exception — the transactional half of ticket 09's rerun-safety invariant).
  DSN from `RIGHTOFREPLY_DATABASE_URL`; a missing DSN raises loudly and the API
  answers 500 `storage_unavailable` in the shared shape — never a fabricated
  success.
- **Migrations** — minimal versioned-SQL runner (`rightofreply/migrations/*.sql`,
  numbered, applied in order, `schema_migrations` table for idempotence). No
  alembic at MVP: fewer moving parts; the upgrade path is noted.
- **Schema (001_articles_spine.sql)** — `articles` exactly per ticket 09
  (source identity, content, `status` CHECK-constrained to the five pipeline
  states, nullable `classified_concerns`, `state_changed_at`) with unique `url`;
  `ingestion_cursors` (one row per source, missing row = never pulled = unknown
  coverage). Chunks/embeddings/flags tables deliberately deferred to their
  slices.
- **Source seam** — ticket 07's uniform `Source` register (kind, terms tier,
  attribution, cadence, retention flags) with a `SourceClient` protocol
  (`fetch_since(cursor) -> list[ArticleRecord] | raise SourceFetchError`);
  `GuardianClient` is implementation #1 against the Open Platform content API
  (`show-fields=headline,bodyText,byline,lastModified`, paged, `from-date`
  window as the cursor, date-granular; articles without storable full text are
  skipped, not stored as husks).
- **Store stage** — insert new URLs as `stored`; newer `updated_at` updates
  content and resets status + nulls `classified_concerns` (downstream re-runs);
  unchanged/older timestamps are no-ops. Batch is one transaction.
- **Ingest runner** — pull, store, advance cursor to the newest
  updated/published date only on success; failed pulls log loudly, leave the
  cursor untouched, and report `success: false` (unknown coverage stays
  unknown).
- **API + CLI** — `POST /ingest/run` and `GET /articles` (status filter, bounded
  paging) behind the ticket-01 boundary; honest 422s as `RequestError`
  (`unknown_source`, `unknown_status`) in the shared error shape; CLI
  (`ingest`, `show-articles`) as a pure API client.
- **Tests** — real-Postgres storage-semantics suite (insert/update-reset/no-op,
  success-only cursor, rerun safety) skipped locally when no container is
  reachable and always run against the pgvector service container in CI;
  HTTP-surface tests for auth/validation/error-shape, storage-independent ones
  runnable anywhere.

Out of scope, unchanged: chunk+embed (session 2), classify+flag (session 3),
scheduler, LLM calls. Note: the storage tests were not exercised locally (no
container runtime on this machine) — they run first push to CI; the HTTP and
unit suites are green locally.
