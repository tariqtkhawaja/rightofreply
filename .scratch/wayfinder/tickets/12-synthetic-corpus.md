---
Status: open
Labels: wayfinder:task
Assignee:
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
