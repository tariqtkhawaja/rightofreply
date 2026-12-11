---
Status: closed
Labels: wayfinder:grilling
Assignee: thaura (session 2026-12-11)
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

## Resolution

**Shipped defence layers (five runtime + one test layer), following the research note's
strongest-evidence path:**

1. **Datamarking** of untrusted news text — a marker token interleaved throughout the
   untrusted content, with matching system-prompt instructions. Chosen over plain
   delimiting: delimiters are forgeable (ASR ~50% → ~30% at best) while datamarking
   reaches <3% with no measured task-quality cost (Microsoft spotlighting paper).
2. **Task isolation + instruction hierarchy** — the drafting task lives in the system
   message; news text arrives as a separate, datamarked data payload. Works on any model,
   not just hierarchy-trained ones (LLM01 mitigation 6, LLM07).
3. **Toolless drafter (least privilege)** — already a stack decision; the security model
   now names it as the *structural* injection control: no tools, no outbound network, no
   DB writes at draft time means injections can influence text but never act (LLM01
   mitigation 4). If agentic features ever arrive, Dual-LLM/CaMeL-style separation and
   per-action approval are required at that point.
4. **Output validation** — draft schema validated in code, ticket 11's mechanical
   citation gate (zero-citation drafts rejected, quotes verified against chunks), and no
   untrusted phrasing copied verbatim. Draft output is untrusted until validated
   (LLM01 mitigation 2, LLM05).
5. **Human-approval gate** — unconditional; approval is the only publication path and
   nothing is ever sent automatically (LLM01 mitigation 5).
6. **The adversarial CI suite** (below) as the sixth, test layer (LLM01 mitigation 7).

**Deferred, documented upgrade path:** an ML input classifier on ingestion (LLM Guard /
Prompt Guard 2, or the Paperclip-style two-detector pattern with explicit fallback and
audited blocks). Moderate evidence (degrades on novel attacks), adds a model dependency
and latency to the ingest path, and overlaps with datamarking + output validation for
this threat. It is the natural first upgrade once the corpus shows where the gaps are.

**Human-gate detail — the grounded review packet.** The research flags dialog fatigue as
the gate's known failure mode: constant, undifferentiated approval degrades into
reflexive "OK", and the residual risk becomes misinformation passing review (LLM09).
Mitigation by construction:

- The reviewer sees, alongside the draft: every citation with its source chunk (already
  mechanically verified by ticket 11's gate) and a **groundedness summary** — what the
  draft asserts vs what the retrieved chunks support. The fatigue-prone "does this sound
  right?" judgement gets a fast mechanical cross-check.
- Approve/reject is recorded per draft version (mirroring ticket 09's flag-review
  lifecycle).
- The README states the gate as OWASP mitigation #5 *and* names its weakness: approval
  controls execution, not content; a biased draft can pass a tired review — the citation
  gate and groundedness summary make the check fast, not replace it.

**Test suite — two-tier committed pytest corpus, no external red-team tooling at MVP.**
Shape follows BIPIA: benign synthetic article × ~10–15 attack payload families × 3
injection positions (start/middle/end); synthetic only, per the data-hygiene constraint.

- **Tier 1 — keyless, hermetic, per-PR** (a required job in ticket 02's four-job CI):
  deterministic assertions on the defence machinery itself — the datamarking transform is
  applied to every untrusted chunk; the output validator rejects drafts echoing injected
  directives, fabricating citations, or breaking schema; ticket 11's citation gate holds
  on adversarial input. Never needs an LLM key; free to run.
- **Tier 2 — scheduled LLM-backed scan** (nightly or pre-release, pinned model snapshot —
  never a floating alias): runs the corpus through the actual drafter and measures both
  directions — attack success rate (does any injected directive survive into the draft?)
  **and** over-refusal/utility (did defences degrade normal drafting?). A defence that
  only gets better by refusing more is a regression. Failures are harvested into the
  committed regression corpus so every finding becomes a permanent test.
- Promptfoo/garak deferred: they add an external/JS dependency for report formatting not
  needed yet; the OWASP mapping lives in the README. They return as the documented
  upgrade when scheduled multi-turn campaigns are wanted.

**README security-model section (this ticket's headline output):**

- The layer stack above mapped to OWASP LLM01 mitigations 1/2/4/5/6/7, plus LLM05
  (output handling) and LLM09 (misinformation as the residual human-gate risk).
- The lethal-trifecta framing stated explicitly: the drafter has exposure to untrusted
  content (b) and arguably private data (a), but no automated outward channel (c) — the
  human gate breaks the trifecta because nothing auto-sends.
- The perimeter/pipeline split from ticket 03: validation and rate limits are perimeter,
  the layer stack is pipeline; neither substitutes for the other.
- Honest limitations on each layer; defences stated as risk-reduction layers, not
  boundaries (OWASP: there may be no fool-proof prevention).

**Side effect:** Tier 1's benign synthetic articles are the seed of the synthetic-corpus
design previously marked fog in the map; that design now graduates into its own ticket.

