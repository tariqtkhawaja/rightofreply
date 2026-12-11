# rightofreply

Media-monitoring and right-of-reply drafting for advocacy organisations. Ingests press
coverage, flags items concerning the organisation or its causes, and drafts grounded
responses **for human review**.

**Nothing is ever sent automatically.** The tool refuses to send; human approval is the
product.

---

## Is this for you?

You run (or work for) an advocacy organisation that appears in the press. You want to
monitor coverage, see at a glance which items concern you, and draft responses your
team reviews before anything leaves the building. This tool automates the monitoring
and the first-draft work — and **only** that. A human approves or rejects every draft;
there is no send function anywhere in the code.

## The five-minute tour (no API keys needed)

Everything below runs against the committed synthetic corpus — fictional entities only,
so nothing real is at risk. The only prerequisites are Python 3.12+ and Docker.

**Terminal 1** — install, start Postgres, start the mocks, configure the API's
environment, run the migrations, then start the API (the last command blocks; leave it
running in this terminal):

```bash
# 1. Install
python -m venv .venv && .venv/bin/pip install '.[dev]'

# 2. Start Postgres with pgvector. The password and database name must match the
#    connection string in step 4; wait for readiness before moving on.
docker run -d --name rightofreply-pg -p 5432:5432 \
  -e POSTGRES_PASSWORD=postgres -e POSTGRES_DB=rightofreply pgvector/pgvector:pg16
docker exec rightofreply-pg pg_isready -U postgres   # wait: "accepting connections"

# 3. Start the mock LLM providers (deterministic stand-ins for the embedder
#    and drafter — keyless, no network, committed at scripts/mock_llm.py)
.venv/bin/python scripts/mock_llm.py &

# 4. Configure the API's environment (database, auth token, and the mock
#    endpoints the embed/draft stages will call), then apply the schema
export RIGHTOFREPLY_DATABASE_URL="postgresql://postgres:postgres@localhost:5432/rightofreply"
export RIGHTOFREPLY_OPERATOR_TOKEN="choose-a-long-random-token"
export EMBEDDING_API_BASE="http://127.0.0.1:9911"
export EMBEDDING_API_KEY="mock"
export DRAFTER_API_BASE="http://127.0.0.1:9911"
export DRAFTER_API_KEY="mock"
.venv/bin/python - <<'PY'
from rightofreply.db import connect
from rightofreply.migrations import run_migrations
with connect() as conn:
    run_migrations(conn)
print("schema ready")
PY

# Seed policy grounding with the same mock model used for news.
.venv/bin/python scripts/add_policy.py demo-housing 'Our housing policy supports community consultation.'

# 5. Start the API — foreground, inheriting the exports above
.venv/bin/uvicorn rightofreply.app:create_app --factory --port 8000
```

**Terminal 2** — a second terminal, because terminal 1 is busy serving the API. The
seed snippet below writes one synthetic article directly to Postgres and every CLI
command is a client of the API, so both need the same exports:

```bash
export RIGHTOFREPLY_DATABASE_URL="postgresql://postgres:postgres@localhost:5432/rightofreply"
export RIGHTOFREPLY_OPERATOR_TOKEN="choose-a-long-random-token"

curl -s http://localhost:8000/health                       # {"status":"ok"} — public
curl -s -H "Authorization: Bearer $RIGHTOFREPLY_OPERATOR_TOKEN" \
  http://localhost:8000/whoami                             # {"operator":"operator"}
```

From here the pipeline is five stages, each idempotent (re-running any stage is always
safe) — still in terminal 2. Seed a synthetic article, then walk it through:

```bash
.venv/bin/python - <<'PY'
from rightofreply.db import connect
with connect() as conn:
    conn.execute(
        """
        INSERT INTO articles (source_id, url, headline, body_text, status)
        VALUES ('guardian', 'https://example.test/demo',
                'Fairfield Civic Trust demands answers over housing record',
                'Housing plans in Fairfield have prompted questions. The council says
                the Fairfield Civic Trust was consulted, but residents disagree.',
                'stored')
        ON CONFLICT (url) DO NOTHING
        """
    )
PY

.venv/bin/python -m rightofreply.cli embed-pending     # chunk + embed
.venv/bin/python -m rightofreply.cli classify-pending  # raise flags (Tier 1 needs no LLM)
.venv/bin/python -m rightofreply.cli show-flags
.venv/bin/python -m rightofreply.cli review-flag 1 confirmed    # the human gate
.venv/bin/python -m rightofreply.cli draft-pending              # cited draft, or a refusal
.venv/bin/python -m rightofreply.cli show-drafts
.venv/bin/python -m rightofreply.cli approve-draft 1            # recorded per version
```

Every draft cites the chunks it was grounded in, and the citations are verified
mechanically — the drafter's own good behaviour is never trusted. What the tour cannot
show you (because the mock providers stand in for them): real Guardian ingestion and
real LLM calls. Those need the keys in the next section.

## Glossary

| Term | Meaning |
|---|---|
| **Article** | One ingested press item, unique by URL. Its `status` records how far it has travelled: `ingested → stored → embedded → classified / flagged`. |
| **Chunk** | A structural slice of an article (or an org policy document), carrying citation metadata. |
| **Flag** | Reviewable evidence that an article concerns the org: tier, matched terms, a mechanically verified supporting quote. Never a boolean. |
| **Review act** | A human decision on a flag: `confirmed` (→ draft queue) or `dismissed` (history). Recorded with a timestamp. |
| **Draft** | The stage's output for a confirmed flag: text + structured citations, versioned. Approval is recorded per version. |
| **Refusal** | A recorded reason the drafter was *not* invoked or its output was rejected — `no-retrievable-coverage` (stored by the pipeline) `no-org-position` (also stored), or a gate refusal. See [Refusals and retries](#refusals-and-retries). |
| **Cursor** | Per-source ingestion position, advanced on success only. A missing or unchanged cursor means coverage is unknown — never a synthesized "all clear". |
| **Source** | A config-declared news provider (Guardian Open Platform at MVP) with its own terms tier and retention rules. |

## With real keys: the full pipeline

Apply migrations first, including 006 for archived evidence. When a cited article
changes, the old cited chunks remain available for review and are excluded from
future retrieval.

Before drafting, load approved policy excerpts in the API environment with
`python scripts/add_policy.py KEY "short excerpt"`. Each unique key adds one
chunk. Reusing a key leaves the existing text untouched. The script sends the
excerpt to the configured embedding provider. Use the same model for policy,
news and queries, and keep demo data in a separate database. Adding an excerpt
does not retire previous policies.

The same five stages, driven by the CLI (a pure API client — all pipeline work happens
behind the authenticated API):

```bash
# Every stage calls an OpenAI-compatible endpoint through its own seam —
# embedder, classifier and drafter each read their own *_API_BASE/*_API_KEY
# (see the [env register](#environment-variables)). One vendor key can be
# shared across all three:
export GUARDIAN_API_KEY="..."          # https://open-platform.theguardian.com (free, non-commercial)
export EMBEDDING_API_BASE="https://api.openai.com/v1"
export EMBEDDING_API_KEY="sk-..."
export CLASSIFIER_API_BASE="https://api.openai.com/v1"
export CLASSIFIER_API_KEY="sk-..."
export DRAFTER_API_BASE="https://api.openai.com/v1"
export DRAFTER_API_KEY="sk-..."

# The CLI is a pure API client — it targets the API, so the API must already
# be running with these same variables in its environment (restart it if it
# was started without them; env changes never reach a running process):
export RIGHTOFREPLY_OPERATOR_TOKEN="..."
export RIGHTOFREPLY_API_BASE="http://localhost:8000"
.venv/bin/python -m rightofreply.cli ingest guardian      # pull + store, success-only cursor
.venv/bin/python -m rightofreply.cli embed-pending        # chunk + embed stored articles
.venv/bin/python -m rightofreply.cli classify-pending     # classify embedded articles
.venv/bin/python -m rightofreply.cli show-articles        # inspect what was stored
.venv/bin/python -m rightofreply.cli show-flags           # review the evidence trail
```

Equivalent API calls: `POST /ingest/run` (`{"source_id": "guardian"}`),
`POST /embed/pending`, `POST /classify/pending`, `GET /articles?status=flagged`,
`GET /flags` — see the [API reference](#api-reference).

### How classification works

Two tiers, and every flag carries reviewable evidence:

- **Tier 1 — direct mentions**: the organisation's name/aliases matched
  deterministically over headline + body. No LLM, no key needed; the supporting quote is
  mechanically extracted from the article.
- **Tier 2 — causes**: configured cause terms go to an OpenAI-compatible chat endpoint.
  The LLM must quote the article verbatim; the quote is verified mechanically before
  anything is stored — an unverifiable quote is a loud failure and the article stays
  `embedded`. Untrusted news text reaches the classifier only behind datamarking +
  task isolation (see the [security model](#security-model)).

### Embeddings

`text-embedding-3-small` at full 1,536 dimensions against any OpenAI-compatible endpoint
(`EMBEDDING_API_BASE` / `EMBEDDING_API_KEY` / `EMBEDDING_MODEL`). Per-row model metadata
means switching models is a table operation, not a schema change.

## Refusals and retries

The draft stage refuses honestly instead of drafting from nothing. A retrieval refusal is stored
as a reviewable row on the flag — it is not a draft, and it never blocks the flag's
retry:

- **`no-retrievable-coverage`** — no news chunk cleared the similarity floor. The
  pipeline checks news first.
- **`no-org-position`** — news cleared the floor but no policy chunk did.
  Both retrieval refusals skip the drafter. A retrieved policy chunk does not
  guarantee that the draft cites it. Check policy alignment before approval.
- **Gate refusal** — the draft has no verified citation. Only quotes matching
  chunks supplied for this request count. Empty citation lists also fail.
  Nothing is stored for the flag; it stays `confirmed` and the next run retries it.

Refused flags re-enter the draft queue automatically when coverage changes (new or
updated articles are ingested and embedded). If the state is unchanged, the run
re-records nothing — a fresh re-confirm of the flag (`POST /flags/{id}/review`) is the
explicit retry trigger. Each refusal or draft is a new version next to the flag's
history, so the trail of what happened and why stays reviewable. Refusal rows cannot be
approved (`422 refusal_not_approvable`): there is no draft there to approve.

## API reference

All routes require `Authorization: Bearer <RIGHTOFREPLY_OPERATOR_TOKEN>` except
`/health`. One shared error shape throughout: `{"error": {"code", "message"}}`.
Validation failures, unknown routes, rate limits and auth failures all speak it.

| Method | Route | Purpose |
|---|---|---|
| GET | `/health` | Public liveness check. |
| GET | `/whoami` | Echo the authenticated operator. |
| POST | `/echo` | Round-trip a string (validation smoke test). |
| POST | `/ingest/run` | Pull a source (`{"source_id": "guardian"}`); success-only cursor. |
| POST | `/embed/pending` | Chunk + embed stored articles. |
| POST | `/classify/pending` | Two-tier classification; raises flags. |
| GET | `/articles` | List articles; `?status=` filter. |
| GET | `/flags` | List flags; `?review_state=` filter. |
| POST | `/flags/{id}/review` | The human gate: `{"action": "confirmed"}` or `{"action": "dismissed"}`. |
| POST | `/draft/pending` | Draft confirmed flags with retrievable coverage. |
| GET | `/drafts` | List drafts with citations; `?flag_id=` filter. |
| POST | `/drafts/{id}/approve` | Record human approval per version. Refusal rows reject with `422`. |

## Environment variables

One register — secrets go in env/secrets, never in code.

| Variable | Purpose | Default | Required |
|---|---|---|---|
| `RIGHTOFREPLY_DATABASE_URL` | Postgres connection string (the pipeline spine). | — | Always |
| `RIGHTOFREPLY_OPERATOR_TOKEN` | API auth token (bearer). | — | Always |
| `EMBEDDING_API_BASE` | OpenAI-compatible embeddings endpoint. | — | Embed/classify/draft stages |
| `EMBEDDING_API_KEY` | Embeddings API key. | — | Same |
| `EMBEDDING_MODEL` | Embedding model. | `text-embedding-3-small` | No |
| `CLASSIFIER_API_BASE` | OpenAI-compatible chat endpoint (Tier 2 classification). | — | Tier 2 (Tier 1 is keyless) |
| `CLASSIFIER_API_KEY` | Classifier API key. | — | Same |
| `CLASSIFIER_MODEL` | Classifier model. | `gpt-4o-mini` | No |
| `DRAFTER_API_BASE` | OpenAI-compatible chat endpoint (drafting). | — | Draft stage |
| `DRAFTER_API_KEY` | Drafter API key. | — | Same |
| `DRAFTER_MODEL` | Drafter model. | `gpt-4o-mini` | No |
| `GUARDIAN_API_KEY` | Guardian Open Platform key. | — | Ingest |
| `GUARDIAN_API_BASE` | Guardian API override. | `https://content.guardianapis.com` | No |
| `RIGHTOFREPLY_API_BASE` | API base the CLI targets. | `http://localhost:8000` | No |
| `RIGHTOFREPLY_RATE_LIMIT_DEFAULT` | Default route limit (requests/min). | `60` | No |
| `RIGHTOFREPLY_RATE_LIMIT_LLM` | Per-route requests/min for `/embed/pending`, `/classify/pending` and `/draft/pending`. | `10` | No |
| `RIGHTOFREPLY_DRAFT_NEWS_FLOOR` | News similarity floor (cosine similarity below which retrieval is empty). | `0.30` | No |
| `RIGHTOFREPLY_DRAFT_ORG_FLOOR` | Org corpus similarity floor. | `0.30` | No |
| `RIGHTOFREPLY_TEST_PG_HOST` | Postgres host for the test suite. | `localhost` | Tests only |

## Security model

Stated as claim + mechanism + honest limitation. Layers reduce risk; none is a boundary.
OWASP guidance is explicit that there may be no fool-proof prevention.

### Perimeter (untrusted requests)

| Claim | Mechanism | Limitation |
|---|---|---|
| Only authenticated requests reach any route except `/health`. | Default-deny boundary applied once at the app level; static operator token from env/secrets, constant-time compared, resolved through a principal seam. Bearer auth; one error shape for 401. | A leaked token is full access — rotation is regenerate-and-restart, documented. TLS is required in any deployment (Railway terminates it); the token is only as safe as the env it lives in. |
| Every request is validated against a strict schema; unknown fields rejected; fields bounded; every response schema-pinned. | pydantic v2 via FastAPI: `extra="forbid"`, bounded fields, `response_model` on every route; 422s speak the shared error shape. | **This is a perimeter layer, not an injection defence.** It constrains request *shape*, never content. See the pipeline defences below. |
| Limit pipeline requests. | Each model route has its own token bucket with the LLM rate. Other protected routes use the default rate. Exhaustion returns 429. | Buckets reset on restart and are local to each process. One request can process many items, so this does not cap total model spend. |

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

Railway (app + Postgres with pgvector pre-enabled, ~$5/mo):

1. Create a Railway project; add the app and a Postgres (pgvector) instance.
2. Set the secrets from the [env register](#environment-variables) in Railway's
   dashboard — never in code. Minimum: `RIGHTOFREPLY_DATABASE_URL`,
   `RIGHTOFREPLY_OPERATOR_TOKEN`, plus the LLM keys the stages you use need.
3. Deploy from git (`railway up` or Railway's GitHub integration).
4. Apply the schema once against the production database (the versioned SQL in
   `src/rightofreply/migrations/`, applied by `rightofreply.migrations.run_migrations`).
5. TLS terminates at Railway's edge; the bearer token never travels unencrypted.

## CI

GitHub Actions on every PR: ruff (lint+format), mypy (strict), pytest against a real
`pgvector/pgvector:pg16` service container, and a required corpus-integrity job
(regeneration byte-identical + honesty scans).

## Synthetic data

Hard constraint: **no real member, activist or supporter data ever enters this repo.**
The corpus (`data/synthetic-corpus/`) is generated from a checked-in registry of
fictional entities (Fairfield Civic Trust, fictional outlets, people, places) —
generation fails on any entity outside the registry, CI denylist-scans the output, and
every document carries visible synthetic framing. The committed corpus must regenerate
byte-identically:

```bash
.venv/bin/python -m corpus.generator --check
```

## Development

```bash
.venv/bin/pytest          # full suite (needs a reachable Postgres+pgvector; skips otherwise)
.venv/bin/ruff check src tests && .venv/bin/ruff format --check src tests
.venv/bin/mypy
```

## License

MIT — see [LICENSE](LICENSE).

## Repository layout

```
src/rightofreply/     the app: API, pipeline stages, CLI, migrations
src/corpus/           synthetic-corpus generator (registry-checked, deterministic)
data/synthetic-corpus the committed generated corpus
scripts/mock_llm.py   keyless mock providers for the five-minute tour
tests/                integration tests against real Postgres+pgvector
scripts/mock_llm.py   keyless mock providers for the five-minute tour
docs/research/        research notes backing design decisions
```

