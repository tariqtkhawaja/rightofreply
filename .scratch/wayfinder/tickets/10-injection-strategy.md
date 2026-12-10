---
Status: open
Labels: wayfinder:grilling
Assignee:
Blocked-by: 06-injection-research.md
---
# Prompt-injection defence strategy and its tests

## Question

Given the closed research ticket, decide the defence strategy for untrusted news text
reaching the drafter: which layered defences ship (delimiting/spotlighting, filtering,
instruction hierarchy, human-approval gate as the last control), which OWASP LLM Top 10
items each addresses, and how the defences are tested — an adversarial test corpus built
from *synthetic* news text (per the data-hygiene constraint) running in CI. The output of
this ticket is the content of the README's headline security-model section.
