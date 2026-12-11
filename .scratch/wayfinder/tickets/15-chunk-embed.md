---
Status: open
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

(appended when resolved)
