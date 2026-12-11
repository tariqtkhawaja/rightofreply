---
Status: closed
Labels: wayfinder:task
Assignee: thaura (session 2026-12-11)
Blocked-by: 09-pipeline-design.md, 08-embedding-choice.md, 11-rag-corpus-citations.md
---
# Chunk + embed: second pipeline slice

## Question

Ticket 09's session 2: the Chunk+Embed stage over stored articles. All design
decisions are closed — do not re-litigate:

- **Ticket 11 (chunking)**: two corpora with a `corpus` discriminator on chunks; news
  chunks are structural (headline+standfirst lead chunk, then paragraph-boundary
  chunks ~300–500 words); citation metadata rides on every chunk.
- **Ticket 08 (embedding)**: `text-embedding-3-small` at full 1,536 dims; vectors in a
  dedicated embeddings table keyed by chunk with per-row `model`/`dimensions` metadata;
  no vector index at launch (exact cosine in indexable query form); pgvector ≥ 0.7.0;
  embedder behind env config (`EMBEDDING_API_BASE`/`EMBEDDING_API_KEY`/
  `EMBEDDING_MODEL`) so any OpenAI-compatible endpoint is a config change;
  **idempotent re-embedding** pinned by ticket 09.
- **Ticket 09 (staging)**: per-article `status` advances `stored → embedded`;
  re-embedding after an article update resets downstream state; stage runners behind
  the API (`POST /embed/pending` in the fixed vocabulary); CLI as pure client;
  testable without an LLM key (mock embedder; real Postgres+pgvector for the
  similarity assertions).

Scope for this session:

- Migration 002: `chunks` table (corpus discriminator, article/document linkage,
  structural metadata for citations) + `embeddings` table (vector(1536), model,
  dimensions per row).
- Chunker: news structural chunking per ticket 11 (headline lead chunk +
  paragraph-boundary ~300–500 words). Org-policy document chunking can land here too
  if the synthetic org corpus's shape supports it; otherwise news-only is the slice.
- Embedder: OpenAI-compatible `/embeddings` client behind env config; a fake for
  tests (deterministic vectors — cosine assertions must be real, not mocked away).
- Runner: `POST /embed/pending` — chunks every `stored` article, embeds chunks,
  marks articles `embedded`; idempotent (re-running chunks+embeds nothing new);
  updated articles (status reset to `stored`) get re-chunked and re-embedded with
  old chunks replaced.
- Tests: real pgvector — chunk boundaries, idempotence, update-reset re-embed,
  exact cosine search finding an obvious match.

Out of scope: classification+flags (session 3), retrieval API surface, similarity
floors / refusal states (drafter slice), any scheduler.

## Resolution

Resolved 2026-12-11 (implementation session), same session as ticket 14. Shipped as
two commits plus a fixture fix; CI green (73 passed against the pgvector container).

- **Migration 002** — `chunks` (corpus CHECK discriminator `news`/`org`; news rows
  link `article_id`, org rows `document_key`, mutually exclusive by CHECK; seq unique
  per parent; headline rides on every chunk for citations) + `embeddings`
  (`vector(1536)`, per-row `model`/`dimensions`/`embedded_at`, keyed by chunk with
  cascade delete). `CREATE EXTENSION vector` ships in the migration. No vector index,
  per ticket 08.
- **Chunker** (`chunking.py`) — headline lead chunk (seq 0) then paragraph-boundary
  packing ~300–500 words; a paragraph is never split; oversized paragraphs stand
  alone. Org-document chunking deferred until the drafter slice defines its input
  shape — the `corpus` discriminator and schema are ready for it.
- **Embedder** (`embedder.py`) — OpenAI-compatible `/embeddings` behind
  `EMBEDDING_API_BASE`/`EMBEDDING_API_KEY`/`EMBEDDING_MODEL`; batch order preserved;
  count mismatch is a loud EmbeddingError.
- **Runner** (`embed_pipeline.py`) — `POST /embed/pending`: per-article transactions
  (never half-chunked), chunk replacement on articles reset to `stored` (ticket 09's
  update semantics carried into this stage), upsert embeddings, advance to
  `embedded`; embedding failure rolls back and leaves the article `stored`. Idempotent:
  a re-run chunks+embeds nothing. CLI gains `embed-pending`.
- **Tests** — deterministic fake embedder (keyword → fixed vector) so pgvector's
  exact cosine (`<=>`) is exercised for real: chunk boundaries, idempotence,
  update-reset re-embed, obvious-match retrieval, rollback on failure. Truncate
  fixture extended for the new FKs.

Out of scope, unchanged: org-corpus chunker body, classify+flag (session 3),
retrieval routes, similarity floors/refusals, scheduler.
