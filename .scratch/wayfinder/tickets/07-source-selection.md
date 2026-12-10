---
Status: closed
Labels: wayfinder:grilling
Assignee: tariq (session 2026-12-10)
Blocked-by: 04-ingestion-legal.md
---
# Which news sources to ingest

## Question

Given the legal/technical facts in the closed research ticket, decide the MVP source
list and mechanism: RSS feeds vs scraping per outlet, which outlets/feeds ship first
(keep it weekend-session sized), and how robots.txt/ToS constraints are honoured in code
or config rather than by promise. The answer must be consistent with the data-hygiene
constraint on the map (public articles only, no real supporter data).

## Resolution

Resolved 2026-12-10 with Tariq (grilling session). Decision: **Guardian Open Platform
as the MVP's only source, with sources as a uniform config-declared concept.**

- **MVP source list (option A)**: one anchor source, done properly — Guardian Open
  Platform API (free non-commercial tier, 500 calls/day, full text, licence key in
  env/secrets per the credential pattern from ticket 01). No other outlets in the
  skeleton; adding source #2 later should be a config entry plus an adapter, not a
  redesign.
- **Source modelling (option A)**: a small `Source` config shape — kind, terms tier,
  attribution string, fetch cadence, reuse/retention flags — and one ingest interface
  every adapter implements. Guardian ships as adapter #1. The **per-source terms
  register is the config itself**, honouring robots.txt/ToS in code/config rather than
  by promise, and making the NLA/fair-dealing posture auditable per source. No plugin
  architecture (YAGNI); Guardian payload quirks stay inside its adapter.
- **Storage and attribution posture (option C)**: retention is a *declared, per-source
  property derived from the terms tier* (`full_text_retained` on the `Source` shape),
  not a global promise. Guardian ships with retention on: article body + URL +
  attribution stored together; embedding is chunk-level; every draft citation carries
  URL + attribution. Future sources with weaker terms simply declare retention off.
- **Cadence and scheduling (C's shape, A's behaviour)**: `cadence` is declared on the
  `Source` shape but enforced nowhere in the MVP — ingestion is a CLI/API-triggered
  incremental pull (through the API, per ticket 01's single front door) with the
  cursor advanced **only on success** (a failed source records "unknown coverage",
  never "no news" — Hermes prior art). Actual scheduling is a deployment concern
  belonging to [02-deployment-ci.md](02-deployment-ci.md).
