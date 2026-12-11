---
Status: closed
Labels: wayfinder:grilling
Assignee: tariq + Thaura (session 2026-12-11)
Blocked-by: 08-embedding-choice.md
---
# RAG corpus design and citation attachment

## Question

Decide what the drafter retrieves from and how citations reach the draft: what the RAG
corpus contains (ingested articles? org-supplied policy/position documents? both — noting
org documents are synthetic in this repo), how documents are chunked and embedded into
pgvector, and how every draft ends up citing the source documents it drew from — a hard
success criterion. Also decide what happens when retrieval returns nothing citeable
(the draft must not invent sources).

## Resolution

Resolved 2026-12-11 with Tariq (grilling session). Decision: **two corpora, structural
chunking, task-shaped retrieval, mechanically-validated structured citations, and an
explicit no-retrieval-no-draft refusal.**

- **Corpus contents** — two distinct corpora from day one, not one mixed pool: the
  **news corpus** (chunks of ingested articles — evidence of *what was said*) and the
  **org corpus** (policy/position documents — evidence of *what the org believes*;
  synthetic in this repo per the data-hygiene constraint, but designed as
  first-class). The drafter is join work — news grounds what's being replied to, org
  corpus makes drafts the org's own voice. Both land in ticket 08's embeddings-table
  machinery with a `corpus` discriminator (`news`/`org`) on chunks; citations always
  say which corpus a chunk came from.
- **Chunking** — structural, per-corpus rules, no sliding windows: news = headline +
  standfirst as one chunk, then paragraph-boundary chunks (~300–500 words), fallback
  sentence-split for oversized paragraphs; org docs = heading-based sections (chunk =
  "the org's position on X"). Every chunk carries its citation metadata: news chunks
  inherit `url`, `published_at`, `attribution` (per ticket 07's Guardian tier); org
  chunks carry `doc_title`, `section_heading`. Chunk table: `id`, `corpus`,
  `source_id`, `chunk_index`, `text`, metadata columns. Structural chosen over
  semantic/embedding-based splitting for determinism and CI-testability.
- **Retrieval** — task-shaped, two parallel queries before drafting: news corpus
  top ~5 (seeded from the flagged article's text) + org corpus top ~3 (seeded from
  the classification verdict's cause terms); the asymmetry is deliberate (news
  abundant, org positions few-and-each-matters). No LLM query-rewriting at MVP; no
  re-ranking, no hybrid/BM25 — exact cosine per ticket 08, with hybrid search as the
  documented upgrade path if golden-retrieval validation shows misses. Both result
  sets enter the drafter's context, each chunk prefixed with its citation metadata;
  every claim must tie to a numbered context chunk.
- **Citations** — structured data from chunk records, never LLM-typed text: the
  drafter returns inline `[n]` markers plus a structured `citations` array
  (`{marker, chunk_id, corpus, url, attribution, quote}`). A **mechanical validation
  gate** runs before a draft is stored: every marker must resolve to a real retrieved
  chunk; a draft with **zero citations is rejected**; each cited `quote` must appear
  in its chunk text (case/punctuation-insensitive) — the guard against invented
  quotes. The review CLI renders draft + citation list (marker, source, URL);
  approving a draft approves its citations with it. Uncited retrieved chunks are
  dropped at render time.
- **Empty retrieval** — "no retrieval, no draft": the drafter LLM is **never
  invoked** when a retrieval minimum isn't met, so there is nothing to inject and
  nothing to cite. News-empty → flag marked `needs-attention:
  no-retrievable-coverage` (a reply with no reported statement to reply to is a
  human-judgement task); org-empty → `needs-attention: no-org-position` (inventing a
  position is worse than silence). Similarity floors are config-declared, tunable by
  golden-retrieval validation without code changes. Thin retrieval (results barely
  clear the floor) drafts, but the review UI surfaces the lowest cited chunk's
  score. Refusal states are first-class pipeline outcomes, not errors — and there is
  deliberately no "draft from model knowledge, uncited" mode.
