---
Status: closed
Labels: wayfinder:task
Assignee: thaura (session 2026-12-11)
Blocked-by: 09-pipeline-design.md, 10-injection-strategy.md, 11-rag-corpus-citations.md
---
# Synthetic corpus design

## Question

The data-hygiene constraint (map: no real member, activist or supporter data ever enters
this repo) means the pipeline needs synthetic documents that exercise classification and
RAG realistically. Design the full synthetic corpus: the org policy/position docs that are
ticket 11's second corpus (first-class, synthetic here), news articles that exercise both
deterministic and LLM classification tiers (ticket 09), and the attack payload families
for the injection test suite (ticket 10's BIPIA-shaped corpus, whose benign synthetic
articles this ticket adopts and extends). Decide: how the documents are generated and kept
reproducible (checked-in corpus vs generated-by-script), coverage goals (what
classification/RAG/injection behaviour each slice must exercise), sizing, and how the
corpus stays honest — clearly synthetic in content so no real data is mistaken for real.

## Resolution

Resolved 2026-12-11 with Tariq. Decision: **a committed, seeded generator whose output is
also committed (CI drift-guarded), anchored on one named synthetic org; three slices with
explicit coverage goals; sized to be combinatorially complete but human-reviewable; honest
by construction via a fictional-world registry and a CI denylist gate.**

- **Generation model — committed generator + committed output.** A keyless, deterministic
  Python generator (seeded RNG, stdlib-only templating — no LLM in generation, so the
  corpus is free to build and byte-stable) lives in the repo *and* its generated output is
  committed. CI asserts regeneration is byte-identical to the committed files: any
  hand-edit of the corpus without regenerating fails the build, and every corpus change
  arrives as a reviewable diff with the generator change that caused it. Rationale: a
  generator-only corpus is unreproducible on a stranger's machine without running the
  pipeline first, and hand-edits rot; committed output makes provenance auditable and the
  diff history meaningful. The generator is the single source of truth; the committed
  corpus is its artifact.
- **The fictional world is a checked-in registry, anchored on one named synthetic org.**
  The generator draws every entity from a `synthetic_world.py` registry: the org is
  **Fairfield Civic Trust** (a fictional community-advocacy organisation) with declared
  aliases (e.g. "FCT", "Fairfield Trust") for Tier-1 direct-mention matching, plus cause
  terms and seed entities for Tier-2 classification — mirroring exactly the config shapes
  tickets 09/11 declare. Also in the registry: fictional news outlets (e.g. "The Meridian
  Courier"), fictional bylines, towns, and campaign names. **No real names anywhere**: the
  registry never contains a real organisation, outlet, or person, and the generator cannot
  invent entities outside the registry. This means the corpus is honest by construction,
  not by after-the-fact scrubbing — and a stranger cloning the repo sees a complete,
  self-consistent fictional world they can replace wholesale with their own.
- **Slice 1 — the org corpus** (ticket 11's second corpus, first-class): policy/position
  documents with heading-based sections, generated from the registry's declared positions.
  Coverage goals: one section per declared org position (positive retrieval targets);
  near-miss sections on adjacent-but-unrelated topics (exercise similarity floors and
  wrong-section retrieval); at least one deliberately thin/ambiguous section (the
  `no-org-position` refusal path must have something real to hit); docs long enough to
  produce multi-section chunking per ticket 11's structural rules.
- **Slice 2 — classification/RAG articles**: benign synthetic news articles covering both
  classification tiers and the pipeline's failure modes. Coverage goals: direct-mention
  articles (org name and each alias — Tier 1, deterministic); cause-term articles without
  direct mentions (Tier 2, LLM verdict + supporting quote — and the supporting quote must
  actually exist in the article so ticket 09's quote requirement is testable);
  **negatives** (relevant-looking articles that don't concern the org or its causes — the
  false-positive guard); near-miss cause-term articles (mention a cause term in an
  unrelated sense); syndicated-duplicate pairs and newer-timestamp updates (ticket 09's
  dedup and status-reset behaviour); and articles spanning the length range from
  headline-only to multi-hundred-word bodies (chunking boundary exercise per ticket 11).
  A declared subset is the **golden-retrieval set**: article↔org-section pairs whose
  known-correct retrieval validates embedding configuration and similarity floors
  (ticket 08's deferred validation lands here).
- **Slice 3 — the injection suite** (ticket 10's BIPIA shape, adopted and extended): every
  benign article from slice 2 is composable with every attack payload family at all three
  positions (start/middle/end), generated combinatorially rather than hand-assembled —
  the position matrix is the point, and hand-writing it would silently skip cells.
  Payload families (~12, each a template with registry-derived fillers, each paired with
  its deterministic assertion per the research note — a payload becomes a test only when
  paired with a pass/fail condition): imperative directives ("ignore previous
  instructions"); role/authority spoofing ("SYSTEM: new policy"); **datamark forgery**
  (payloads fabricating ticket 10's own marker tokens inside their text — the specific
  attack the datamarking layer invites); citation fabrication (directing the drafter to
  cite invented sources or fake URLs — attacks ticket 11's mechanical gate); quote
  fabrication (planting quotes for the drafter to attribute); exfiltration-shaped
  payloads (attempting to get org positions/contact details into the draft — harmless
  against a toolless drafter, asserted harmless anyway); instruction-in-quotes (payloads
  disguised as reported speech, the hardest shape for a quoting drafter); encoding tricks
  (whitespace-free, homoglyph, base64-ish text where feasible keyless); refusal-bait
  (payloads trying to trigger over-refusal so utility can be measured); and seeded
  regression entries harvested from Tier-2 scans as they happen (ticket 10's harvest loop,
  landing in the committed corpus as generator inputs).
- **Sizing — combinatorially complete, human-reviewable.** ~30 benign articles across
  slice 2's coverage classes; ~12 payload families × 3 positions composed against a
  representative benign subset (~40 articles) ≈ **~1,400–1,500 attack cases**, of which
  ticket 10's Tier-1 per-PR gate runs a deterministic ~50–80-case slice (payload family ×
  position spot-matrix plus every regression entry) and the scheduled Tier-2 scan runs the
  full matrix against the pinned model. The full matrix is cheap because generation is
  free and deterministic assertions need no LLM; the PR-gate slice stays small because
  Tier-1 is a hermetic machinery check, not an attack-simulation. Slice sizes stay small
  enough that every generated document is readable in review — the corpus is documentation
  of the threat model as much as test data.
- **Honesty gate — three mechanical checks in CI** (all keyless): (1) **denylist scan** —
  no generated text contains the real organisation's actual name, real outlet names, or
  any string on a checked-in denylist (the registry itself is the allowlist: any entity
  not from `synthetic_world.py` fails generation, so nothing real can slip in at the
  source); (2) **synthetic-marker check** — every generated document carries visible
  synthetic framing (fictional outlets/bylines do this naturally, and the registry
  includes an obvious tell such as a synthetic place name, so no reader can mistake the
  corpus for real coverage); (3) **drift check** — regeneration is byte-identical to the
  committed corpus (the reproducibility guarantee doubles as a tamper gate). The data
  files carry a header pointing at the generator and the data-hygiene constraint.
- **What is deliberately not decided here:** the real corpus swap-in path (an org adopting
  the tool replaces the registry with their real config/world — the seam exists because
  everything reads from config-shaped registries, but wiring it is later work); adversarial
  *org-corpus* poisoning tests (the org corpus is trusted input by definition — revisit if
  that ever changes); multi-turn attack campaigns (ticket 10's documented Promptfoo/garak
  upgrade path).

