---
Status: closed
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

## Resolution

Resolved 2026-12-10 by research subagent. Findings (with sources):
[`docs/research/injection-defences.md`](../../../docs/research/injection-defences.md) on
branch `research/injection-defences` (commit aa3bbd9).

Facts for the decision:

- **OWASP LLM Top 10 (2025)**: prompt injection is still **LLM01**, now split direct/
  indirect, with seven named mitigations — including segregating/identifying external
  content, human approval for high-risk actions, and adversarial testing. OWASP is candid
  that no fool-proof prevention exists and RAG/fine-tuning don't mitigate it. 2023→2025
  changes: Insecure Output Handling → **LLM05 Improper Output Handling**; new entries
  **LLM07 System Prompt Leakage**, **LLM08 Vector & Embedding Weaknesses**, **LLM09
  Misinformation** (from Overreliance); plugin design folded into Excessive Agency /
  Supply Chain.
- **Defences with evidence**: spotlighting/datamarking (Microsoft Research) cut attack
  success rate from ~50% to <3% at no task-quality cost — plain delimiting is forgeable
  and weaker; instruction hierarchy (OpenAI 2024) adds 30–63% robustness but doesn't
  eliminate injection — practical corollary: task instructions in the system message,
  untrusted content passed separately; privilege separation (Willison's Dual-LLM, DeepMind's
  CaMeL) — rightofreply's toolless drafter + unconditional human-approval gate sits in the
  safest corner of this design space (breaks the "lethal trifecta"). Residual risk:
  reviewer fatigue letting misinformation pass human review → maps to **LLM09**.
- **Testing**: established corpora — BIPIA (86k indirect-injection prompts; benign-content
  × payload × position structure directly imitable), InjecAgent, AgentDojo; tooling —
  garak, PyRIT, Promptfoo (CI-native, OWASP-mapped reports). Converged CI pattern: fast
  per-PR gate (~30–80 deterministic-assertion cases) + nightly full scan + versioned
  regression corpus — all buildable from *synthetic* news text, matching the
  data-hygiene constraint.

The note includes a defence-layer→OWASP-item mapping table and eight "Recommendations to
consider" — the decision itself belongs to
[10-injection-strategy.md](10-injection-strategy.md), now unblocked.

