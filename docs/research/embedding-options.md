# Embedding model options and pgvector configuration

**Date:** 2026-12-10
**Ticket:** [05-embedding-options.md](../../.scratch/wayfinder/tickets/05-embedding-options.md) (research; the embedding decision itself lives in 07-embedding-choice.md)
**Scope:** Facts gathered from primary provider docs (OpenAI, Voyage, Mistral, pgvector) and managed-Postgres provider docs. No decision is made here.

---

## Facts for the decision

### 1. Candidate embedding models reachable via OpenAI-compatible APIs

The stack is fixed to OpenAI-compatible hosted APIs. Mistral's embedding endpoint is
literally OpenAI-shaped (`POST /v1/embeddings` with an `input` field); Voyage and
OpenAI are natively compatible; open-weight models can be served behind any
OpenAI-compatible endpoint (vLLM, TEI, LiteLLM, etc.). All figures below are from
provider pages as of 2026-12-10; prices are per 1M input tokens (embeddings bill
input tokens only).

| Model | Provider / access | Dimensions | Max input | $/1M tokens | Quality signals |
| --- | --- | --- | --- | --- | --- |
| `text-embedding-3-small` | OpenAI API (OpenAI-compatible) | 1,536 default; shortenable via `dimensions` param (Matryoshka) | 8,192 tokens | $0.02 (Batch API: $0.01) | MTEB 62.3%; the de-facto default; vectors are unit-normalized so cosine ≈ dot product |
| `text-embedding-3-large` | OpenAI API | 3,072 default; shortenable via `dimensions` | 8,192 tokens | $0.13 (Batch: $0.065) | MTEB 64.6%; OpenAI notes the 256-dim truncated version still beats ada-002 at 1,536 |
| `voyage-4-lite` | Voyage API | 1,024 default; Matryoshka 256/512/1024/2048 | 32,000 tokens | $0.02 (200M free tokens on v4 generation) | Current Voyage generation; tops Voyage's own RTEB retrieval benchmark |
| `voyage-4` | Voyage API | 1,024 default; Matryoshka 256/512/1024/2048 | 32,000 tokens | $0.06 | Mid tier of the current generation |
| `voyage-4-large` | Voyage API | 1,024 default; Matryoshka 256/512/1024/2048 | 32,000 tokens | $0.12 | Highest quality tier of the current generation |
| `voyage-3.5` / `voyage-3.5-lite` | Voyage API | 1,024 default; Matryoshka 256/512/1024/2048 | 32,000 tokens | $0.06 / $0.02 | Now classified "older models" — no free tokens; Voyage says v4 is strictly better |
| `mistral-embed` (`mistral-embed-23-12`) | Mistral La Plateforme (`/v1/embeddings`) | 1,024 fixed (no dimension parameter) | 8K tokens | $0.10 (cached input $0.01) | Single fixed model, released Dec 2023; no published MTEB figure; French/EU inference available |
| Open-weight: `bge-m3`, `gte-*-v1.5`, `all-MiniLM-L6-v2`, `Qwen3-Embedding-*` | self-hosted or hosted behind OpenAI-compatible endpoints (vLLM/TEI/LiteLLM) | e.g. BGE-M3 1,024 / 8K ctx; MiniLM 384; Qwen3-Embedding-8B up to 4,096 | model-dependent (BGE-M3 8K; MiniLM ~512) | hosting cost only (e.g. ~$0.80/hr for an always-on L4 → only cheaper than a $0.02 API above roughly 11k tokens/sec sustained) | MTEB leaderboard is the usual comparison point; BGE-M3 is a common multilingual choice |

**Relevance to news-length text** (a news article is typically 500–1,500 tokens):

- **8K context is already ample.** OpenAI and Mistral's 8,192-token limit and Voyage's
  32,000-token limit are all far above a single article; any of these models can embed
  a whole article without chunking. Long context is a differentiator only if the tool
  later embeds full transcripts or long-form documents in one shot.
- **Dimension flexibility matters more than raw dimension count** for this scale.
  OpenAI (`dimensions` param) and Voyage (Matryoshka 256/512/1024/2048) let the
  dimension be chosen per request; `mistral-embed` does not (fixed 1,024).
- **At this tool's corpus size, token price is effectively a non-issue.** Embedding
  10,000 articles × ~800 tokens ≈ 8M tokens: ~$0.16 on `text-embedding-3-small`,
  ~$0.50 on `mistral-embed`, ~$0.48 on `voyage-4`. Even `text-embedding-3-large`
  is ~$1.04. Quality/recall on news-style text (short factual prose, entity-heavy)
  should be the deciding axis, plus operational factors (EU data residency via
  Mistral regional inference, single-vendor consolidation with the chat LLM, etc.).
- **Mixing models is not possible in one vector space.** Vectors from different
  models (or different dimension settings) cannot be compared; switching models means
  re-embedding the whole corpus and migrating the column. Cost of re-embedding is
  trivial at this scale; the migration is the real cost.
- Voyage's older-model table (`voyage-3.x`) no longer carries free tokens, and Voyage
  itself marks the 4-series as strictly better — for new work, prefer `voyage-4*`
  over `voyage-3*` if Voyage is chosen.

### 2. pgvector configuration: HNSW vs IVFFlat

From the pgvector README and docs (https://github.com/pgvector/pgvector):

| | HNSW | IVFFlat |
| --- | --- | --- |
| Structure | multi-layer graph | k-means clustered lists |
| Speed-recall trade-off | better | worse |
| Build time / memory | slower, more memory | faster, less memory |
| Build on empty table | yes (no training step) | no — centroids come from rows present at build time |
| Ongoing inserts | handled well | fine, but centroids go stale as data drifts; occasional rebuild |
| Tuning knobs | `m` (default 16), `ef_construction` (64); per-query `hnsw.ef_search` (default 40) | `lists` (default 100); per-query `ivfflat.probes` (default 1 — far too low; start at `sqrt(lists)`) |

**When each matters at this tool's expected scale (thousands of articles, not millions):**

- pgvector's own guidance for IVFFlat `lists` is `rows / 1000` up to 1M rows. For
  ~10k articles that is ~10 lists; for ~100k, ~100 lists. At these sizes **an index
  may not even be needed**: with a few thousand rows of 1,024–1,536-dim vectors, a
  sequential scan with exact search is typically low single-digit milliseconds and
  gives *perfect* recall. pgvector's README itself notes exact search is the default
  with no index.
- A common pattern is to **start with no index (exact search)** and add one only when
  the corpus grows into the high tens of thousands of rows or latency becomes
  measurable.
- When an index is added, **HNSW is the community and vendor default** (Supabase
  explicitly recommends it; pgvector's README describes its better speed-recall
  trade-off). Its ability to be created on an empty table and tolerate continuous
  inserts suits a monitoring tool that ingests articles continuously — exactly the
  case where IVFFlat's fixed centroids degrade.
- IVFFlat's niche (faster build, less build memory) only becomes relevant at
  millions of rows, which is beyond this tool's horizon. It also requires building
  *after* loading data and periodic `REINDEX INDEX CONCURRENTLY` after distribution
  shifts.
- Small-table caveat: the Postgres planner may prefer a sequential scan even when an
  index exists; only queries with `ORDER BY <vector op> ... LIMIT` can use the index.
  Verify with `EXPLAIN ANALYZE`.

**Version requirements and managed-provider availability (as of late 2026):**

- Latest pgvector release: **0.8.7** (Oct 2026). HNSW arrived in 0.5.0; `halfvec`,
  `bit`, `sparsevec` and their index opclasses arrived in **0.7.0**; IVFFlat
  iterative scans and HNSW index improvements in 0.8.0.
- Provider versions seen in their docs (Nov–Dec 2026): **Neon 0.8.7** (all plans,
  `CREATE EXTENSION vector;`), **Supabase** tracks recent versions (0.7.0+ needed
  for halfvec indexing; version pinning is ignored — project default is used),
  **Cloud SQL 0.8.5** (PG 13+), **Amazon RDS / Aurora 0.8.2** (PG 13+; 0.8.6 on PG 18),
  **Azure Database for PostgreSQL 0.8.2** (must allowlist `VECTOR` in
  `azure.extensions`). All major managed providers include pgvector; only the
  version differs.
- Practical minimum for the schema options below: **0.7.0** (halfvec). Anything
  offered by a managed provider today comfortably exceeds this, but RDS/Aurora
  0.8.2 vs Neon 0.8.7 is worth noting if provider choice ever matters.
- 0.8.3–0.8.7 contain fixes for HNSW index corruption during VACUUM and an IVFFlat
  build buffer overflow — prefer the newest version the provider offers.

### 3. How dimension choice constrains the pgvector schema

From the pgvector README / docs:

| Type | Element | Max stored dims | Max **indexed** dims | Bytes per value |
| --- | --- | --- | --- | --- |
| `vector(n)` | 4-byte float | 16,000 | **2,000** | 4n + 8 |
| `halfvec(n)` | 2-byte float | 16,000 | **4,000** | 2n + 8 |
| `bit(n)` | 1 bit | — | 64,000 | n/8 + 8 |
| `sparsevec(n)` | index + float | 1,000,000,000 (16,000 non-zero) | 1,000 non-zero | 8 × non-zero + 16 |

Consequences for the candidate models:

- **All candidate API models fit `vector` comfortably.** 1,024 / 1,536 dims are far
  below the 2,000-dim index cap; even OpenAI's full 3,072-dim `text-embedding-3-large`
  *stores* fine (limit is 16,000) but **cannot be indexed as `vector`**. Options for
  >2,000 dims: request fewer dimensions from the model (both OpenAI and Voyage
  support this), or index the column as `halfvec` (up to 4,000):
  `CREATE INDEX ... USING hnsw ((embedding::halfvec(3072)) halfvec_cosine_ops);`
- The type modifier is optional for storage but **required for indexing** —
  `vector` with no dimension fails at index creation.
- **Storage math:** a `vector(1024)` value is 4,104 bytes; `vector(1536)` is 6,152
  bytes — both exceed Postgres's ~2 KB TOAST threshold, so they are stored out of
  line. At thousands of articles this is negligible (10k × 6 KB ≈ 60 MB before
  indexes), but keeping embeddings in their own table keyed by article ID (or using
  `halfvec`, which halves size) is a cheap future-proofing option if rows also carry
  large text.
- The column dimension is fixed at table creation (`vector(1536)`). **Changing
  embedding model or dimension requires a schema migration and full re-embed**, since
  vectors from different spaces are not comparable. Locking the dimension in the
  column is fine, but record `model` + `dimensions` as metadata columns on the
  articles/embeddings table so a migration knows what needs re-embedding.
- Distance operator must match the index opclass: cosine queries (`<=>`) need
  `vector_cosine_ops` (or `halfvec_cosine_ops`). All the providers above emit
  normalized vectors, where cosine and inner product are equivalent.

---

## Recommendations to consider

*(For the decision in 07-embedding-choice.md — not a decision.)*

1. **Default candidate: `text-embedding-3-small` (1,536 dims, $0.02/1M)** or
   **`voyage-4-lite` / `voyage-4` (1,024 dims, $0.02–0.06/1M, 32K context, 200M free
   tokens)**. Both are cheap enough that token price is irrelevant at this corpus
   size; choose on retrieval quality against a small evaluation set of the tool's
   actual news text, and on operational fit (e.g. keeping one vendor vs EU-only
   inference).
2. **Prefer a model with a dimension parameter** (OpenAI `-3-*`, Voyage `-4-*`) over
   a fixed-dimension model (`mistral-embed`): it keeps the option of shrinking the
   column later without re-embedding, and all sane dims (256–2,048) index as
   `vector` without touching `halfvec`.
3. **Schema:** `vector(1024)` or `vector(1536)` column (whichever model wins), a
   `halfvec`-based expression index only if >2,000 dims are ever chosen, and
   `model`/`dimensions` metadata columns to make model migrations explicit.
4. **Indexing:** start with **no vector index** — exact search is the pgvector
   default and is fast at thousands of rows. Add an **HNSW** index (not IVFFlat)
   when the corpus reaches roughly the high tens of thousands of rows or latency
   becomes measurable; HNSW builds on an empty table and tolerates the continuous
   ingest pattern. IVFFlat is only interesting at millions of mostly-static rows.
5. **Require pgvector ≥ 0.7.0** (halfvec) and prefer the newest the provider offers
   (0.8.3–0.8.7 include important HNSW/VACUUM fixes). All major managed providers
   qualify: Neon 0.8.7, Cloud SQL 0.8.5, RDS/Aurora 0.8.2+, Azure 0.8.2+, Supabase
   current.
6. **Plan for re-embedding as a routine operation, not an emergency.** At ~8M tokens
   per 10k-article re-embed, the API cost of switching models is under $1; keep the
   embedding pipeline idempotent so a model swap is a re-run, not a rewrite.

---

## Sources

- OpenAI — Vector embeddings guide (models, dimensions parameter, MTEB table):
  https://platform.openai.com/docs/guides/embeddings
- OpenAI — text-embedding-3-small model page (price $0.02/1M): https://platform.openai.com/docs/models/text-embedding-3-small
- OpenAI — text-embedding-3-large model page (price $0.13/1M): https://platform.openai.com/docs/models/text-embedding-3-large
- Voyage AI — Text embeddings (dimensions, 32K context, Matryoshka sizes): https://docs.voyageai.com/docs/embeddings
- Voyage AI — Pricing (v4 and v3.x prices, 200M free tokens on v4): https://docs.voyageai.com/docs/pricing
- Voyage AI — voyage-4 family overview: https://docs.voyageai.com/docs/embeddings and blog posts https://blog.voyageai.com/2024/09/18/voyage-3 and https://blog.voyageai.com/2025/01/07/voyage-3-large
- Mistral — Text embeddings (1,024-dim output, `/v1/embeddings` OpenAI-shaped endpoint): https://docs.mistral.ai/inference/embeddings/text-embeddings
- Mistral — Mistral Embed model page (8K context, $0.10/1M): https://docs.mistral.ai/models/mistral-embed-23-12
- Mistral — Pricing page: https://docs.mistral.ai/inference/pricing
- pgvector — README (HNSW/IVFFlat trade-offs, dimension limits, halfvec, lists/probes guidance): https://github.com/pgvector/pgvector
- pgvector — CHANGELOG (0.8.7 latest; 0.7.0 halfvec; 0.8.0 iterative scans): https://github.com/pgvector/pgvector/blob/master/CHANGELOG.md
- Supabase — Vector indexes (HNSW recommended; dimension limits per pgvector version): https://supabase.com/docs/guides/ai/vector-indexes
- Neon — pgvector extension (0.8.7 on all plans): https://neon.com/docs/extensions/pgvector
- AWS — RDS extension versions (pgvector 0.8.2; 0.8.6 on PG 18): https://docs.aws.amazon.com/AmazonRDS/latest/PostgreSQLReleaseNotes/postgresql-extensions.html
- Google Cloud — Cloud SQL extensions (pgvector 0.8.5 on PG 13+): https://docs.cloud.google.com/sql/docs/postgres/extensions
- Azure — PostgreSQL extensions overview (0.8.2, `VECTOR` allowlist): https://learn.microsoft.com/en-us/azure/postgresql/extensions/concepts-extensions-by-engine
