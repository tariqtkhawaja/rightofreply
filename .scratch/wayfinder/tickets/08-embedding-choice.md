---
Status: closed
Labels: wayfinder:grilling
Assignee: tariq (session 2026-12-10)
Blocked-by: 05-embedding-options.md
---
# Embedding model and pgvector configuration choice

## Question

Given the closed research ticket's options, pick the embedding model and the pgvector
configuration (index type, schema, dimensions) for this tool's scale. Decide with the
open-questions trade-off in mind: cost, quality on news-length text, and lock-in to one
provider vs OpenAI-compatible portability. The decision should be one a stranger can
reproduce from the README with their own API key.

## Resolution

Resolved 2026-12-10 with Tariq (grilling session). Decision: **`text-embedding-3-small`
at full 1,536 dimensions, vectors in a dedicated table, no index at launch.**

- **Model: `text-embedding-3-small` (OpenAI), 1,536 dims (full default, not shrunk).**
  Chosen on operational fit and stranger-clone reproducibility rather than a bespoke
  quality eval: one vendor, one key, the same OpenAI-compatible shape as the rest of the
  stack; the de-facto default a stranger can reproduce trivially. Voyage `voyage-4-lite`
  was the runner-up (likely better retrieval on news text, 32K context, free tokens) but
  adds a second vendor for an unproven margin on our corpus. Cost is a non-issue either
  way (~$0.16 per 10k-article re-embed), and the portability seam (below) plus recorded
  metadata keep the exit cheap — if the golden retrieval check (below) fails badly, the
  choice is reopened with data.
- **Schema: `vector(1536)` in a dedicated embeddings table**, not a column on articles
  — `embedding_id`, `chunk_id` (FK; chunk shape is ticket 11's decision), the vector,
  `model text`, `dimensions int`, `created_at`. Keeps article rows light (vectors are
  TOASTed either way), makes a model swap a table operation. No `halfvec` — plain
  `vector` indexes fine below the 2,000-dim cap. `model`/`dimensions` per row make any
  future migration explicit about what needs re-embedding.
- **Indexing: none at launch.** Exact search over thousands of vectors is low
  single-digit ms with perfect recall. Retrieval queries written in indexable form
  (`ORDER BY embedding <=> $query LIMIT k`) so adding an HNSW index later is one
  `CREATE INDEX` with zero code change. HNSW (not IVFFlat) is the documented upgrade
  path, trigger: high tens of thousands of rows or measurable latency. IVFFlat ruled
  out (needs training data, stale centroids under continuous ingest, millions-of-rows
  niche). Stated floor: **pgvector ≥ 0.7.0** (all major managed providers exceed it).
- **Distance metric: cosine (`<=>`)**, matching the eventual `vector_cosine_ops`
  opclass; provider vectors are unit-normalized.
- **Portability seam: the embedder is env-configured** — `EMBEDDING_API_BASE`,
  `EMBEDDING_API_KEY`, `EMBEDDING_MODEL`, dimensions — defaulting to OpenAI's endpoint
  and `text-embedding-3-small`. No provider imports in application code; only the
  OpenAI-shaped HTTP call. README documents it as "bring your own OpenAI-compatible
  embedder".
- **Verification: accepted on published benchmarks for the MVP.** No eval now; instead,
  tickets 09/11's synthetic corpus must include a **golden retrieval check** (synthetic
  article + query terms → expect it in top-k), which doubles as the model-validation
  harness. **Idempotent re-embedding is pinned as a requirement on ticket 09**: a model
  swap is a re-run job writing new `model`/`dimensions` rows, not a rewrite.

Also noted: Thaura (backend.thaura.ai) has no `/v1/embeddings` endpoint, so it cannot be
the embedder; it is recorded as a candidate for the chat/drafter LLM — a decision this
ticket does not make.
