---
Status: open
Labels: wayfinder:grilling
Assignee:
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
