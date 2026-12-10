---
Status: open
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
