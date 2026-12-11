# rightofreply

Media-monitoring and right-of-reply drafting for advocacy organisations. Ingests press
coverage, flags items concerning the organisation or its causes, and drafts grounded
responses **for human review**.

**Nothing is ever sent automatically.** The tool refuses to send; human approval is the
product.

## What it does

- Ingests press coverage (Guardian Open Platform at MVP) into Postgres with pgvector.
- Classifies articles: direct mentions deterministically, cause relevance via LLM with a
  supporting quote for every flag.
- Drafts right-of-reply responses grounded in retrieved news chunks and the
  organisation's own policy documents — **every draft cites its sources**, and a draft
  with zero citations is rejected mechanically, not by the LLM's good behaviour.
- Presents drafts for review in a CLI. Approval is recorded per draft version. Nothing
  is published, emailed, or posted by the tool — there is no send function to approve.

## Quick start

```bash
python -m venv .venv && .venv/bin/pip install '.[dev]'

# Credentials (env/secrets only — never in code):
export RIGHTOFREPLY_OPERATOR_TOKEN="choose-a-long-random-token"   # API auth
export RIGHTOFREPLY_DATABASE_URL="postgresql://.../rightofreply"  # pipeline spine
# export OPENAI_API_KEY=...        # LLM key (pipeline sessions)
# export GUARDIAN_API_KEY=...      # news source key (ingest sessions)

.venv/bin/uvicorn rightofreply.app:create_app --factory --port 8000

curl http://localhost:8000/health                       # public
curl -H "Authorization: Bearer $RIGHTOFREPLY_OPERATOR_TOKEN" \
  http://localhost:8000/whoami                          # {"operator":"operator"}

# Regenerate the synthetic corpus (byte-identical; CI enforces this):
.venv/bin/python -m corpus.generator --check
```

### Pipeline: ingest → embed → classify

The pipeline stages run behind the API. With `RIGHTOFREPLY_DATABASE_URL` and
`GUARDIAN_API_KEY` set:

```bash
.venv/bin/python -m rightofreply.cli ingest guardian      # pull + store, success-only cursor
.venv/bin/python -m rightofreply.cli embed-pending        # chunk + embed stored articles
.venv/bin/python -m rightofreply.cli classify-pending     # classify embedded articles, raise flags
.venv/bin/python -m rightofreply.cli show-articles        # inspect what was stored
.venv/bin/python -m rightofreply.cli show-flags           # review the evidence trail
```

Or drive the API directly: `POST /ingest/run` (`{"source_id": "guardian"}`),
`POST /embed/pending`, `POST /classify/pending`, `GET /articles?status=flagged`, and
`GET /flags`. Schema ships as versioned
SQL migrations applied by `rightofreply.migrations`; a failed pull leaves the cursor
where it was — coverage stays unknown, never a synthesized "all clear". Re-running any
stage is always safe: ingest dedups by URL, the embed stage re-chunks only articles
whose updates reset them to `stored`, and the classify stage re-classifies only
articles whose updates reset them to `embedded` — reviewed flags survive as history,
unresolved ones are replaced. Embeddings are `text-embedding-3-small` at full
1,536 dimensions against any OpenAI-compatible endpoint configured via
`EMBEDDING_API_BASE` / `EMBEDDING_API_KEY` / `EMBEDDING_MODEL`; per-row model metadata
means switching models is a table operation, not a schema change.

Classification is two-tier (every flag carries reviewable evidence):

- **Tier 1 — direct mentions**: the organisation's name/aliases are matched
  deterministically over headline + body. No LLM, no key needed; the supporting quote
  is mechanically extracted from the article.
- **Tier 2 — causes**: configured cause terms go to an OpenAI-compatible chat endpoint
  (`CLASSIFIER_API_BASE` / `CLASSIFIER_API_KEY` / `CLASSIFIER_MODEL`). The LLM must
  quote the article verbatim; the quote is verified mechanically before anything is
  stored — an unverifiable quote is a loud failure and the article stays `embedded`.
  Untrusted news text reaches the classifier only behind datamarking + task isolation
  (see the security model).

The synthetic corpus under `data/synthetic-corpus/` is entirely fictional — see
[Synthetic data](#synthetic-data) below.

## Security model

Stated as claim + mechanism + honest limitation. Layers reduce risk; none is a boundary.
OWASP guidance is explicit that there may be no fool-proof prevention.

### Perimeter (untrusted requests)

| Claim | Mechanism | Limitation |
|---|---|---|
| Only authenticated requests reach any route except `/health`. | Default-deny boundary applied once at the app level; static operator token from env/secrets, constant-time compared, resolved through a principal seam. Bearer auth; one error shape for 401. | A leaked token is full access — rotation is regenerate-and-restart, documented. TLS is required in any deployment (Railway terminates it); the token is only as safe as the env it lives in. |
| Every request is validated against a strict schema; unknown fields rejected; fields bounded; every response schema-pinned. | pydantic v2 via FastAPI: `extra="forbid"`, bounded fields, `response_model` on every route; 422s speak the shared error shape. | **This is a perimeter layer, not an injection defence.** It constrains request *shape*, never content. See the pipeline defences below. |
| Rate limits bound the cost of expensive operations; LLM-triggering routes are capped separately. | In-app, per-route, bearer-token-keyed token bucket; limits from env config; 429s in the shared shape. | In-memory counters: reset on restart, uncoordinated across processes. This bounds metered spend; it does not defend against a determined attacker (that is the edge/proxy's job). |

### Pipeline defences against prompt injection (OWASP LLM Top 10)

Untrusted news text reaches the drafter by design. The defence is layered; each layer
maps to OWASP LLM01 mitigations unless noted:

1. **Datamarking** of untrusted news text — a marker token interleaved throughout the
   content, with matching system-prompt instructions (mitigation 6). Chosen over
   delimiting: delimiters are forgeable; datamarking drops measured attack success to
   <3% with no task-quality cost (Microsoft spotlighting research).
2. **Task isolation + instruction hierarchy** — the drafting task lives in the system
   message; news arrives as a separate datamarked data payload (also LLM07).
3. **Toolless drafter** — the structural control: no tools, no outbound network, no DB
   writes at draft time (mitigation 4). Injections can influence text; they cannot *act*.
4. **Output validation** — draft schema validated in code; the mechanical citation gate
   (zero-citation drafts rejected, quotes verified against source chunks); no untrusted
   phrasing copied verbatim (mitigation 2; LLM05 improper output handling).
5. **Human-approval gate** — unconditional; approval is the only publication path
   (mitigation 5). Honest weakness: approval controls *execution*, not *content* — a
   biased draft can pass a tired review (LLM09 misinformation is the residual risk). The
   review packet (citations + groundedness summary) makes the check fast, not optional.
6. **The adversarial test suite** — a BIPIA-shaped synthetic corpus (benign article ×
   payload family × 3 positions) running in CI (mitigation 7). Tier 1 is a keyless,
   hermetic per-PR gate on the defence machinery itself; Tier 2 is a scheduled LLM-backed
   scan on a pinned model snapshot measuring both attack success **and over-refusal** —
   a defence that only gets better by refusing more is a regression.

**Deferred upgrade path:** an ML input classifier on ingestion (LLM Guard / Prompt Guard
2) — the first addition once the corpus shows where gaps are.

**Lethal trifecta framing:** the drafter has exposure to untrusted content and arguably
private data, but **no automated outward channel** — nothing auto-sends. The human gate
breaks the trifecta.

**Perimeter vs pipeline:** validation and rate limits are perimeter; the layer stack
above is pipeline. Neither substitutes for the other.

### The refusal that is the product

The tool does not send anything. There is no auto-send mode, no scheduled delivery, no
integration that posts. If a future phase adds delivery, it ships with its own
threat model — the absence of an outward channel is a load-bearing security property.

## Deployment

Railway (app + Postgres with pgvector pre-enabled, ~$5/mo). Deploy-from-git: `railway up`
for the first deploy; secrets (operator token, LLM key, source API key) live in Railway's
secrets, never in code.

## CI

GitHub Actions on every PR: ruff (lint+format), mypy (strict), pytest against a real
`pgvector/pgvector:pg16` service container, and a required corpus-integrity job
(regeneration byte-identical + honesty scans).

## Synthetic data

Hard constraint: **no real member, activist or supporter data ever enters this repo.**
The corpus is generated from a checked-in registry of fictional entities (Fairfield
Civic Trust, fictional outlets, people, places) — generation fails on any entity outside
the registry, CI denylist-scans the output, and every document carries visible synthetic
framing. The committed corpus must regenerate byte-identically.

## Development

```bash
.venv/bin/pytest          # full suite
.venv/bin/ruff check src tests && .venv/bin/ruff format --check src tests
.venv/bin/mypy
```

Design decisions and their reasoning live in `.scratch/wayfinder/` (map + tickets).
