---
Status: open
Labels: wayfinder:grilling
Assignee:
Blocked-by: 08-embedding-choice.md
---
# RAG corpus design and citation attachment

## Question

Decide what the drafter retrieves from and how citations reach the draft: what the RAG
corpus contains (ingested articles? org-supplied policy/position documents? both — noting
org documents are synthetic in this repo), how documents are chunked and embedded into
pgvector, and how every draft ends up citing the source documents it drew from — a hard
success criterion. Also decide what happens when retrieval returns nothing citeable
(the draft must not invent sources).
