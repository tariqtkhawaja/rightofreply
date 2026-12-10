---
Status: open
Labels: wayfinder:research
Assignee: research subagent (injection-research)
Blocked-by:
---
# Prompt-injection defence landscape for untrusted news text

## Question

Surface the facts the injection-defence decision waits on ([10-injection-strategy.md](10-injection-strategy.md)
is blocked on this). Context: rightofreply feeds untrusted news text to an LLM that
drafts an organisation's public response — this defence is a headline feature, and the
destination requires it documented against the OWASP LLM Top 10. Investigate:

- Current OWASP LLM Top 10 (2025+) items relevant to ingestion of untrusted text:
  prompt injection (direct and indirect), and what changed from the 2023 list.
- Defence techniques with evidence: input/output filtering, spotlighting/delimiting
  untrusted content, instruction hierarchies, privilege separation (the human-approval
  gate as a control), and what the OWASP/genAI security guidance actually recommends.
- How these defences are *tested*: known benchmark suites (e.g. injection test corpora),
  and how other projects structure adversarial tests in CI.

Record findings in this repo's research notes; AFK ticket resolved by a /research
subagent.
