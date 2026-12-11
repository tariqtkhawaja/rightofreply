---
Status: open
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

(appended when resolved)
