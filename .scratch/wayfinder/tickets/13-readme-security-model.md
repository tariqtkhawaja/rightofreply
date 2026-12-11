---
Status: open
Labels: wayfinder:grilling
Assignee: thaura (session 2026-12-11)
Blocked-by: 01-auth-scope.md, 02-deployment-ci.md, 03-security-components.md, 09-pipeline-design.md, 10-injection-strategy.md, 11-rag-corpus-citations.md, 12-synthetic-corpus.md
---
# README security-model wording and the stranger-clone walkthrough

## Question

The final assembly check for the skeleton milestone. All security-model *content* is now
decided (tickets 01, 02, 03, 10; corpus honesty via 12), but nothing has written the
README. Decide: the README's structure and the exact wording posture for the headline
security-model section (claim+mechanism+limitation per ticket 03; the layer stack,
OWASP mapping, lethal-trifecta framing, perimeter/pipeline split, and honest limitations
per ticket 10; auth posture per ticket 01; deployment/CI story per ticket 02); what the
tool states it does and refuses to do (auto-send never); and the walkthrough proving a
stranger can clone the repo, follow the README, run it with their own API key and the
synthetic corpus, and see every draft cite its sources — fixing whatever gaps the
walkthrough exposes.
