---
Status: open
Labels: wayfinder:grilling
Assignee:
Blocked-by: 07-source-selection.md, 08-embedding-choice.md
---
# Ingestion-to-classification pipeline design and failure modes

## Question

Design the pipeline from ingested coverage to flagged items: stages, state stored per
article, what "concerns the organisation or its causes" means operationally for
classification, and — the heart of the ticket — the failure modes and their handling
(duplicate/updated articles, misclassification, feed outages, partial ingestion).
Size the answer so the whole pipeline is buildable across a few weekend sessions, with
the first session's slice identifiable. A /prototype may be used if a concrete pipeline
sketch would raise the discussion; the decision itself is this ticket's product.

## Prior art

- **Hermes agent ecosystem** (`NousResearch/hermes-agent`, MIT) — its ingestion plugins
  ("Super Vault", competitor-news-monitor skill) model three disciplines worth
  considering here: cutoffs advance only on success (a failed source records "unknown
  coverage", never "no news"); deduplication by underlying *event*, collapsing
  syndicated/rewritten coverage rather than deduping by URL; and one shared scan
  pipeline so every source type gets identical metadata, dedup, and storage treatment.
  Relevant as patterns for this ticket's failure-mode design — not as a dependency
  (general agent runtime; adopting it would put a tool-using agent in front of
  untrusted news text and expand the attack surface rightofreply's design removes).
