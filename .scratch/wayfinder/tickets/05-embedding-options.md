---
Status: closed
Labels: wayfinder:research
Assignee: research subagent (embedding-options)
Blocked-by:
---
# Embedding model options and pgvector configuration

## Question

Surface the facts the embedding decision waits on ([07-embedding-choice.md](07-embedding-choice.md)
is blocked on this). Stack is fixed: Postgres with pgvector, OpenAI-compatible hosted LLM
API. Investigate:

- Embedding model candidates reachable via OpenAI-compatible APIs (OpenAI, Voyage,
  Mistral, open weights served via compatible endpoints) — dimensions, cost per 1M
  tokens, context length, quality signals for news-length text.
- pgvector configuration: ivfflat vs hnsw indexing, when each matters at this tool's
  expected scale (thousands of articles, not millions), and pgvector version requirements.
- How embedding dimension choice constrains the pgvector schema.

Record findings in this repo's research notes; AFK ticket resolved by a /research
subagent.

## Resolution

Resolved 2026-12-10 by research subagent. Findings (with sources):
[`docs/research/embedding-options.md`](../../../docs/research/embedding-options.md) on
branch `research/embedding-options` (commit 48b89c4).

Facts for the decision:

- **All candidates are OpenAI-compatible**: `text-embedding-3-small` (1,536 dims,
  shortenable, 8,192 tokens, $0.02/1M), `text-embedding-3-large` (3,072 dims, $0.13/1M),
  Voyage `voyage-4`/`-4-lite`/`-4-large` (1,024 dims default, Matryoshka 256–2048, 32K
  context, $0.02–0.12/1M, 200M free tokens), `mistral-embed` (1,024 dims fixed, 8K
  context, $0.10/1M, EU inference), and open weights (BGE-M3, Qwen3-Embedding) behind
  vLLM/TEI/LiteLLM — open weights only pay off at high sustained volume.
- **At this corpus scale token price is a non-issue** (thousands of articles ≈ single-digit
  dollars per full re-embed); quality on news-length text and operational fit should
  decide. 8K context already covers whole articles.
- **pgvector**: HNSW is the default choice (better speed-recall, builds on empty tables,
  tolerates continuous ingest); IVFFlat only pays off at millions of mostly-static rows.
  At thousands of articles, *no* vector index (exact scan) is likely fastest with perfect
  recall. Latest release 0.8.7; managed providers run 0.8.2–0.8.7 (Neon most current).
  `halfvec` needs pgvector ≥ 0.7.0; 0.8.3–0.8.7 contain HNSW/VACUUM corruption fixes.
- **Schema**: `vector` indexes only 2,000 dims (`halfvec` 4,000); all candidates except
  full 3,072 index fine as `vector`. Column dimension is fixed at table creation —
  changing models means a migration + full re-embed, so carry `model`/`dimensions`
  metadata columns and keep the embed pipeline idempotent.

Recommendations to consider (the decision itself belongs to
[08-embedding-choice.md](08-embedding-choice.md), now unblocked): default candidates
`text-embedding-3-small` vs `voyage-4-lite`/`voyage-4`; start with no index, add HNSW
when scale justifies; pgvector ≥ 0.7.0.

