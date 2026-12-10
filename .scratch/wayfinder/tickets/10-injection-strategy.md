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

## Prior art

- **Paperclip** (`paperclipai/paperclip`, MIT) — agent platform with prompt-injection
  prevention on tool results: always-on regex pattern detection + opt-in model-backed
  classifier, falling back to regex when the model is unavailable; flagged content
  blocked with a reason code and audit-logged with the detector that fired. Relevant
  as a pattern for the ingestion pre-filter layer (two detectors, explicit fallback,
  audited blocks) — not as a dependency (TypeScript agent platform; rightofreply is a
  toolless drafter by design). Regex matching catches naive attempts only; it is one
  cheap layer, never the defence.
