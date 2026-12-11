---
Status: closed
Labels: wayfinder:grilling
Assignee: thaura (session 2026-12-11)
Blocked-by:
---
# Deployment target and CI for the skeleton

## Question

Where does the skeleton deploy, and what runs in CI? Constraints from the destination:
"deployed" is part of the first shippable milestone, the stack is Python/FastAPI/Postgres
with pgvector (so the target must run Postgres+pgvector — a managed DB with pgvector
support or a container), the LLM key lives in env/secrets never in code, and the cadence
is weekend-sized fortnightly sessions — so the target must be cheap to keep running and
boring to operate. Decide: hosting target, how Postgres+pgvector is provided, and the
minimum CI (lint, tests, and — given prompt-injection defences are a headline feature —
whether the injection test suite runs in CI).

## Resolution

**Hosting target:** low-cost PaaS with deploy-from-git — `git push` is the whole release
process. Ruled out a small VPS + Docker Compose (cheapest in absolute terms) because the
ops burden (patching, TLS, on-call) is the opposite of "boring to operate" at a
fortnightly cadence.

**Platform + database:** Railway (app) + Railway Postgres (data). One platform, one bill,
pgvector pre-enabled (`CREATE EXTENSION vector`), backups/PITR handled, ~$5/mo — "cheap",
not free, is the bar. Runner-ups recorded: Fly.io app + Neon Postgres (generous free
tier, but two vendors/two dashboards; Fly's own managed Postgres lacks pgvector), and
Supabase Postgres (free tier, but dashboard gravity pulls toward Supabase features
beyond the DB).

**CI:** GitHub Actions, per PR, four jobs:

1. **ruff** — lint + format (one tool, boring, standard).
2. **mypy** — type check (typed FastAPI is the stack norm).
3. **Tests** — unit tests plain; integration tests against a real
   `pgvector/pgvector:pg16` service container. Justified by tickets 09 and 11: per-article
   status/resumability, unique-URL dedup, and mechanical citation validation only mean
   something against real Postgres+pgvector; fakes would test a fiction.
4. **Injection test suite — required job, not optional.** Per ticket 06's decision
   ("BIPIA-style synthetic corpora in a per-PR CI gate"): the adversarial synthetic corpus
   runs against the defence layers. The deterministic layers (delimiting/spotlighting,
   filtering) need no LLM key, so the job stays hermetic and cheap.

**Explicitly out of scope for minimum CI:** deploy automation (first deploys are manual
`railway up`; automate once the skeleton ships), coverage gates, dependency/security
scanners.

**Consequences:** ticket 03 can assume a single-container FastAPI app behind Railway's
proxy; the README security model names Railway secrets for the LLM key, Guardian API key,
and the bearer token.

