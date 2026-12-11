---
Status: closed
Labels: wayfinder:grilling
Assignee: thaura (session 2026-12-11)
Blocked-by:
---
# API skeleton security components: rate limiting and input validation choices

## Question

The destination names rate limiting and input validation as skeleton features. Which
concrete mechanisms ship? Decide: the rate-limiting approach (library vs gateway, what
limits), the validation stack (pydantic/FastAPI conventions vs anything extra), and what
"documented" means for these two in the README's security model. Keep it sized to one
session — the deep prompt-injection defence strategy has its own ticket
([10-injection-strategy.md](10-injection-strategy.md)); do not duplicate it here.

## Resolution

**Validation stack:** pydantic v2 via FastAPI's built-in validation — nothing extra.
Concretely:

- Every request body/query/param is a typed pydantic model; no raw `dict` anywhere.
- Strict models: `extra="forbid"`, so unexpected fields are rejected, not silently
  dropped.
- Bounded fields (string length caps, list item limits) declared in the models
  themselves — limits live in one place.
- `response_model` on every route: what the API emits is pinned as tightly as what it
  accepts.
- One shared error shape for 422s, extending ticket 01's 401 vocabulary — one error
  language across the API surface, per the map's design-language direction.

Ruled out a second validation layer (msgspec, voluptuous): throughput is a non-issue at
this scale and a second vocabulary would fracture the API's design language.

**Rate limiting:** in-app, per-route, keyed on the bearer token — fits ticket 01's
single-principal model. Token-bucket (slowapi or a thin equivalent middleware).
Differentiated limits: a low default (~60 req/min) on cheap routes and a much tighter cap
(~10/min) on LLM-touching routes, because the real threat being bounded is **metered LLM
spend**, not DDoS — that remains Railway's edge problem. In-memory counters, no Redis
(first piece of infra the skeleton doesn't need; one process, one operator, restart
clearing counters is acceptable). Limits read from env config, not hardcoded. 429s use
the shared error shape. Stated honestly: counters reset on restart and do not coordinate
across processes — this bounds spend, it does not defend against a determined attacker.

**"Documented" in the README security model:** two short entries, each written as
*claim + mechanism + honest limitation*, not marketing:

- *Input validation* — claim: every request validated against a strict schema before any
  handler; unknown fields rejected; all fields bounded; all responses schema-pinned.
  Explicit framing: validation is a **perimeter layer, not an injection defence** — the
  README says so plainly so nobody over-claims it.
- *Rate limiting* — claim: per-route limits bound the cost of expensive operations;
  LLM-triggering routes are capped separately. Limitation stated: in-memory, resets on
  restart.

Both entries carry a one-line pointer to the separate prompt-injection-defences section
(ticket 10's output), keeping the perimeter (auth, validation, rate limits) and pipeline
defences visibly distinct layers in the security model.

**Consequences:** the shared error shape now covers 401/403/422/429 as one vocabulary;
ticket 10 inherits a clean perimeter/pipeline split to build on.

