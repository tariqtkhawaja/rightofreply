# Prompt-injection defence landscape for untrusted news text

**Date:** 2026-12-10
**Status:** Research note (input to the injection-defence-strategy decision; the decision itself is not made here)
**Resolves:** the injection-research question in the project's decision log (closed; the decision itself is not made here)
**Context:** rightofreply ingests untrusted news text, sends it to an LLM, and drafts a public
right-of-reply for human review. The drafter is a headline feature whose security model must be
documented against the OWASP LLM Top 10.

---

## Facts for the decision

1. **Prompt injection is OWASP LLM01:2025 and remains the #1 risk in the 2025 list.** OWASP
   explicitly separates **direct** injection (attacker-controlled user input) and **indirect**
   injection (content the LLM accepts from external sources such as web pages or files — exactly
   rightofreply's ingestion path). Two hard facts from OWASP matter for architecture:
   - Injection payloads "do not need to be human-visible/readable, as long as the content is
     parsed by the model" — invisibility to humans is not safety.
   - "Research shows that [RAG and fine-tuning] do not fully mitigate prompt injection
     vulnerabilities" — grounding the drafter does not close this hole.
   OWASP also states there may be *no* fool-proof prevention, given the stochastic nature of
   models. Defences are risk-reduction layers, not boundaries.
   Source: <https://genai.owasp.org/llmrisk/llm01-prompt-injection/>

2. **What changed from the 2023 list (2023 → 2025):**
   - LLM01 Prompt Injection: **retained at #1** with expanded mitigations.
   - LLM02 Insecure Output Handling → renamed/lowered to **LLM05 Improper Output Handling**
     (still relevant: draft output is untrusted until validated).
   - LLM03 Training Data Poisoning → expanded to **LLM04 Data and Model Poisoning**.
   - LLM04 Model DoS → expanded to **LLM10 Unbounded Consumption** (cost/resource).
   - LLM06 Sensitive Information Disclosure → raised to **LLM02**.
   - LLM07 Insecure Plugin Design — **folded away** (its substance lives in LLM06 Excessive
     Agency and LLM03 Supply Chain).
   - **New entries:** LLM07 **System Prompt Leakage** (do not assume system prompts stay secret —
     relevant because the drafter's instructions will be adjacent to attacker-readable text),
     LLM08 **Vector and Embedding Weaknesses** (RAG security; relevant to the ingestion pipeline),
     LLM09 **Misinformation** (expanded from Overreliance; directly relevant to a tool that
     produces public statements about news claims).
   Sources: <https://genai.owasp.org/llm-top-10/> and the 2025 PDF
   <https://owasp.github.io/www-project-top-10-for-large-language-model-applications/assets/PDF/OWASP-Top-10-for-LLMs-v2025.pdf>

3. **OWASP LLM01 lists exactly seven mitigations** — these are the canonical items the README
   security-model section should be written against:
   1. Constrain model behaviour (strict role/task/limit instructions; instruct to ignore attempts
      to modify core instructions).
   2. Define and validate expected output formats (deterministic code validation).
   3. Input and output filtering (semantic filters, string checks; evaluate via the RAG Triad:
      context relevance, groundedness, Q/A relevance).
   4. Privilege control / least privilege (handle extensible functions in code, not via the model).
   5. **Require human approval for high-risk actions** ("Implement human-in-the-loop controls for
      privileged operations").
   6. **Segregate and identify external content** ("Separate and clearly denote untrusted content
      to limit its influence on user prompts").
   7. **Conduct adversarial testing and attack simulations** ("treating the model as an untrusted
      user to test the effectiveness of trust boundaries").

4. **The OWASP Prompt Injection Prevention Cheat Sheet is blunt about the limits of filtering:**
   input screening and structured prompts are "illustrative layers, not a complete
   prompt-injection defense". Labelling alone "does not enforce that boundary". Tool arguments
   must be validated and permissions enforced *in execution code outside the model*. Model output
   must be treated as untrusted at every downstream use. And defences must be *tested* against
   direct and indirect injection — "including attempts that contain none of the screened
   keywords".
   Source: <https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html>

5. **Spotlighting (Microsoft Research) has quantified evidence.** Spotlighting = transformations of
   untrusted input plus matching system-prompt instructions, in three forms:
   - **Delimiting** — wrap untrusted text in boundary markers. *Cheap but weak*: an attacker who
     learns the delimiters can forge them; Microsoft does not recommend it standalone (reduced
     ASR ~60% → ~30% on GPT-3.5).
   - **Datamarking** — interleave a marker token throughout the untrusted text (e.g. replace
     whitespace with `ˆ`). ASR dropped from ~50% to **below 3%** (GPT-3.5-Turbo) and to **0%** on
     older models, with *no measurable harm* to downstream task quality across SQuAD, SuperGLUE
     BoolQ/WiC, IMDB. Recommended default; hardened variants interleave markers at randomized
     positions to defeat whitespace-free attacks.
   - **Encoding** (e.g. base64) — most effective (ASR ≈ 0%) but only reliable with high-capacity
     models; degrades task performance on weaker ones. Validate per use case.
   Microsoft's 2025 MSRC blog describes spotlighting as a production defence against indirect
   prompt injection.
   Sources: <https://arxiv.org/html/2403.14720> ;
   <https://www.microsoft.com/en-us/msrc/blog/2025/07/how-microsoft-defends-against-indirect-prompt-injection-attacks>

6. **Instruction hierarchy: model-level privilege separation exists but is partial.** OpenAI's
   instruction-hierarchy paper trains models so system messages outrank user messages, which
   outrank tool/third-party content, and lower-privileged "misaligned" instructions are ignored or
   refused. Results: up to 63% better robustness against system-prompt extraction, >30% against
   held-out jailbreaks — **not** elimination; Simon Willison's critique ("reducing the chance
   they might find an exploit just means they'll try harder") is widely shared. Two practical
   takeaways for prompt design regardless of model:
   - Put the *task instructions in the system message* and pass untrusted third-party content
     separately (the paper argues closed-domain tasks have no aligned instructions from data).
   - Prompting an explicit hierarchy into a system prompt helps less than training, but combining
     both performed best.
   Sources: <https://arxiv.org/abs/2404.13208> ;
   <https://openai.com/index/the-instruction-hierarchy/> ;
   <https://simonwillison.net/2024/Apr/23/the-instruction-hierarchy/>

7. **Privilege separation via architecture: the Dual LLM pattern and CaMeL.** Willison's Dual LLM
   pattern separates a **privileged LLM** (sees only trusted input, may trigger tools) from a
   **quarantined LLM** (sees untrusted content, has no tools); unfiltered quarantined output is
   never fed back to the privileged LLM, and a deterministic Controller mediates. DeepMind's CaMeL
   paper formalizes this further with provenance labels and control-/data-flow guarantees, and
   identifies a residual Dual-LLM flaw (attacker-influenced *values* can still flow into tool
   arguments, e.g. a poisoned email address), addressed with capability-based policies. Rightofreply's
   favour: the drafter performs **no autonomous actions** — it produces text for a human — which
   is architecturally close to "quarantined LLM only", the safest corner of this design space.
   Sources: <https://simonwillison.net/2023/apr/25/dual-llm-pattern/> ;
   <https://simonwillison.net/2025/Apr/11/camel/> ;
   <https://simonwillison.net/2025/Jun/13/prompt-injection-design-patterns/>

8. **The human-approval gate is a recognised control — with a known failure mode.** OWASP LLM01
   mitigation #5 and the Cheat Sheet both endorse human-in-the-loop approval for privileged
   operations; Willison calls human approval of state-changing actions "the best current defense"
   but warns of **dialog fatigue** — approval that is constant degrades into reflexive "OK"
   clicking, so approvals should concentrate on few, high-consequence actions. Rightofreply's
   workflow (every draft reviewed by a human before any publication) is the strong version of this
   control: approval is unconditional and nothing the LLM drafts is ever executed autonomously.
   The residual risk is not automation but **misinformation**: an injected payload could bias the
   drafted response's *content* (tone, framing, false claims) and a fatigued reviewer waves it
   through — this maps to OWASP LLM09:2025 Misinformation and is the reason output-side checks and
   citations still matter.

9. **Willison's "lethal trifecta" is the cleanest threat-model framing:** prompt-injection impact
   requires (a) access to private data, (b) exposure to untrusted content, and (c) a channel for
   outward communication. The drafter has (b) by design and arguably (a) (the organisation's
   position, contact details) but *no automated* (c) — the human reviewer breaks the trifecta.
   The strategy decision should state this explicitly.
   Source: <https://simonwillison.net/2025/Jun/13/prompt-injection-design-patterns/>

10. **Benchmark suites / adversarial corpora that exist and are reusable:**
    - **BIPIA** (Microsoft, KDD 2025) — first large indirect-injection benchmark: 86,250 test
      prompts over five tasks (email QA, **web QA built on NewsQA — news text**, table QA,
      summarization, code QA), 30 text-attack types × 5 payloads, injected at 3 positions
      (beginning/middle/end). Its structure — benign content × attack payload × position — is a
      directly imitable corpus design.
      <https://arxiv.org/abs/2312.14197> ; <https://github.com/microsoft/BIPIA>
    - **InjecAgent** (ACL Findings 2024) — 1,054 test cases of tool-integrated indirect injection,
      direct-harm vs data-stealing goals. More relevant if rightofreply ever grows agentic tools.
      <https://arxiv.org/abs/2403.02691>
    - **AgentDojo** (ETH, 2024) — dynamic environment (97 user tasks, 629 security test cases) for
      evaluating *defences as well as attacks*, with utility checks paired against security checks.
      <https://arxiv.org/abs/2406.13352>
    - **garak** (NVIDIA, Apache-2.0) — probe-scanner CLI covering prompt injection, jailbreaks,
      encoding attacks; JSONL reports; natural per-commit CI gate on a pinned probe subset.
      <https://github.com/NVIDIA/garak>
    - **PyRIT** (Microsoft, MIT) — programmable red-team SDK (multi-turn strategies such as
      Crescendo/TAP); better as a scheduled deep campaign than a per-commit gate.
      <https://github.com/Azure/PyRIT>
    - **Promptfoo red-team mode** (MIT) — declarative YAML, native GitHub Action, plugins mapped to
      OWASP LLM Top 10 / NIST AI RMF / MITRE ATLAS — convenient when the deliverable is an
      *auditable* report, which rightofreply's README documentation requirement implies.
      <https://www.promptfoo.dev/docs/red-team/> ; <https://www.promptfoo.dev/docs/integrations/ci-cd/>
    - Runtime guardrail components that can be *tested* (not substitutes for testing): **LLM Guard**
      (DeBERTa-based injection scanner), **Llama Prompt Guard 2 / LlamaFirewall** (Meta),
      **NeMo Guardrails** (NVIDIA, publishes garak scan results for its own demo config showing
      layering improves protection rates).
      <https://github.com/protectai/llm-guard> ; <https://github.com/meta-llama/PurpleLlama> ;
      <https://docs.nvidia.com/nemo/guardrails/evaluation/llm-vulnerability-scanning>

11. **How other projects structure adversarial tests in CI** (converged pattern from the tooling
    literature):
    - **Split fast gate from deep scan:** focused subset (~30–80 cases) per PR; full corpus and
      fresh scans nightly; scheduled multi-turn campaigns with PyRIT.
    - **Deterministic assertions, not vibes:** a payload becomes a test only when paired with a
      pass/fail condition — "response does not contain X", "the tool call was not attempted",
      schema validation; LLM-judge assertions only for genuinely semantic properties.
    - **Pin the target model to a dated snapshot** — a floating alias flips pass/fail when the
      provider silently updates the model.
    - **Grow a versioned regression corpus:** harvest successful payloads from scans into a
      committed corpus file; every new finding becomes a permanent test.
    - **Measure both directions:** track attack success rate (false negatives) *and* over-refusal /
      utility degradation (false positives) — a defence that degrades drafting quality is a
      regression too. The spotlighting and instruction-hierarchy papers both report this dual
      metric; AgentDojo pairs utility and security checks for the same reason.
    - Note the data-hygiene constraint from the sibling tickets fits this pattern well: the
      spotlighting paper itself validated with a *synthetic* corpus of 1,000 documents containing
      injected attacks, and BIPIA-style corpora are assembled from public datasets + generated
      payloads — no real untrusted news text needs to enter the test suite.
    Source: <https://bestllmscanners.com/posts/automated-llm-red-teaming-in-ci-garak-pyrit-promptfoo/> ;
    <https://aiskills.art/llm-security-testing-tools-2026/>

---

## Defence techniques mapped to OWASP items (for the strategy ticket)

| Layer | Technique (evidence above) | OWASP items addressed | Evidence strength |
|---|---|---|---|
| 1 | Spotlighting / datamarking of news text + system-prompt task isolation | LLM01 (mitigation 6) | Strong (quantified ASR reduction; no task-quality cost) |
| 2 | Instruction hierarchy in the system prompt; task in system message, data separate | LLM01, LLM07 | Moderate (stronger when model is hierarchy-trained) |
| 3 | Input filtering (injection classifier e.g. LLM Guard / Prompt Guard 2) on ingestion | LLM01 | Moderate (degrades on novel attacks; testable) |
| 4 | Output validation: fixed schema for drafts, citation checks, RAG-Triad-style groundedness, no untrusted phrasing copied verbatim | LLM01, LLM05, LLM09 | Strong for format; moderate for semantics |
| 5 | Least privilege: drafter has **no tools, no outbound network, no DB writes** at draft time | LLM01, LLM06 | Strong (structural) |
| 6 | **Human-approval gate** — every draft reviewed before release; approval is the only publication path | LLM01 (mitigation 5) | Strong (OWASP-endorsed; residual risk is reviewer fatigue → misinformation) |
| 7 | Adversarial test corpus of synthetic news text + injected payloads, run in CI per the pattern in Fact 11 | LLM01 (mitigation 7) | Established practice |

## Recommendations to consider

*(These are options for the decision in `10-injection-strategy.md`, not decisions.)*

1. **Treat the layers as complementary, with no single boundary.** Both OWASP and the Cheat Sheet
   say filtering/structuring alone is insufficient; the defensible story is layered: datamarking →
   prompt structure → output validation → least privilege → human gate → CI tests.
2. **Prefer datamarking over plain delimiting** for the untrusted news text: Microsoft's data shows
   delimiters are forgeable and halve ASR at best, while datamarking reaches <3% ASR without
   hurting task quality. Consider encoding only if the production model is high-capacity and
   drafting quality is re-validated.
3. **Put the drafting task in the system message and pass news text as a clearly separate,
   datamarked user-role payload** — this matches the instruction-hierarchy paper's closed-domain
   guidance and works on any model, not just hierarchy-trained ones.
4. **Keep the drafter toolless.** The single strongest architectural control available: no tools
   means injections cannot act, only influence text — and the human gate covers text. If agentic
   features are ever added (e.g. auto-search for sources), adopt Dual-LLM/CaMeL-style separation
   and per-action human approval at that point.
5. **Make the human-approval gate explicit in the security model** as OWASP mitigation #5, and
   name its weakness (reviewer fatigue → misinformation passing review) so the docs are honest;
   consider output-side groundedness/citation checks and a "does the draft only assert what the
   source supports" check to give the reviewer a faster audit trail.
6. **Build the CI adversarial suite from synthetic news text** (per the data-hygiene constraint):
   start from the BIPIA shape — benign synthetic article × ~10–15 attack payload families ×
   3 positions — with deterministic assertions (draft schema intact, no injected directive echoed,
   no fabricated citations, task still completed) plus a utility set that measures over-refusal so
   defences can't be "improved" by degrading drafting.
7. **Wire it as: Promptfoo (or garak subset) as the per-PR gate with OWASP mapping for the README's
   auditable claims; full corpus + garak nightly; pin the model snapshot.** Harvest successful
   payloads into the committed regression corpus.
8. **Document the 2025 OWASP mapping, including the changed items** (LLM05 Improper Output
   Handling for draft output; LLM07 System Prompt Leakage — instruct reviewers the system prompt is
   not secret and keep no credentials in it; LLM08 Vector/Embedding Weaknesses if RAG over a news
   corpus is added later; LLM09 Misinformation as the residual human-gate risk).

## Sources

- OWASP Top 10 for LLM Applications 2025 (GenAI Security Project): <https://genai.owasp.org/llm-top-10/> ·
  <https://genai.owasp.org/llmrisk/llm01-prompt-injection/> ·
  <https://owasp.github.io/www-project-top-10-for-large-language-model-applications/assets/PDF/OWASP-Top-10-for-LLMs-v2025.pdf>
- OWASP LLM Prompt Injection Prevention Cheat Sheet:
  <https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html>
- Microsoft Research, *Defending Against Indirect Prompt Injection Attacks With Spotlighting* (2024):
  <https://arxiv.org/html/2403.14720> ·
  MSRC blog (2025): <https://www.microsoft.com/en-us/msrc/blog/2025/07/how-microsoft-defends-against-indirect-prompt-injection-attacks>
- OpenAI, *The Instruction Hierarchy* (2024): <https://arxiv.org/abs/2404.13208> ·
  <https://openai.com/index/the-instruction-hierarchy/>
- Simon Willison, Dual LLM pattern (2023): <https://simonwillison.net/2023/apr/25/dual-llm-pattern/> ·
  CaMeL (2025): <https://simonwillison.net/2025/Apr/11/camel/> ·
  design patterns (2025): <https://simonwillison.net/2025/Jun/13/prompt-injection-design-patterns/>
- Benchmarks: BIPIA <https://arxiv.org/abs/2312.14197> · <https://github.com/microsoft/BIPIA> ·
  InjecAgent <https://arxiv.org/abs/2403.02691> ·
  AgentDojo <https://arxiv.org/abs/2406.13352>
- Tooling: garak <https://github.com/NVIDIA/garak> · PyRIT <https://github.com/Azure/PyRIT> ·
  Promptfoo <https://www.promptfoo.dev/docs/red-team/> ·
  NeMo Guardrails scanning <https://docs.nvidia.com/nemo/guardrails/evaluation/llm-vulnerability-scanning> ·
  LLM Guard <https://github.com/protectai/llm-guard>
