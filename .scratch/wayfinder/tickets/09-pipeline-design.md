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
