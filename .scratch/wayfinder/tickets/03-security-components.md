---
Status: open
Labels: wayfinder:grilling
Assignee:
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
