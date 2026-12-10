---
Status: closed
Labels: wayfinder:research
Assignee: research subagent (ingestion-legal)
Blocked-by:
---
# Ingestion legal and technical constraints: RSS vs scraping

## Question

What are the legal and practical constraints on ingesting news coverage for a
media-monitoring tool — RSS feeds vs scraping? Surface the facts a source-selection
decision waits on ([06-source-selection.md](06-source-selection.md) is blocked on this):

- Which major UK/international news outlets and agencies offer RSS feeds, and their terms.
- What robots.txt and ToS considerations distinguish RSS ingestion from scraping for the
  outlets likely to matter to advocacy organisations (especially UK outlets — BBC,
  Guardian, regional press, agencies like PA).
- How other open-source media-monitoring projects handle this (precedent and licences).
- Any fair-dealing / fair-use considerations for storing and quoting article text in a
  right-of-reply drafting context (UK focus).

Record findings in this repo's research notes; this is an AFK ticket resolved by a
/research subagent — no human exchange required.

## Resolution

Resolved 2026-12-10 by research subagent. Findings (with sources):
[`docs/research/ingestion-legal.md`](../../../docs/research/ingestion-legal.md) on branch
`research/ingestion-legal` (commit f4401e4), since merged to `main`.

Facts for the decision:

- **RSS-first, scraping-last is both the legally and operationally safer posture.** RSS is
  a deliberate machine-facing channel; HTML crawling at major UK outlets is expressly
  forbidden — BBC robots.txt: "No scraping, crawling, or systematic extraction… No text and
  data mining… No creating datasets"; Guardian: other uses "not permitted, incl. LLM/ML/
  AI-related purposes"; Reuters: automated collection prohibited without prior written
  consent.
- **Terms differ sharply per source**: BBC RSS free but "personal and non-commercial" with
  attribution; Guardian Open Platform has a usable free non-commercial API tier (500
  calls/day, full text) with paid commercial/TDM tier; **Reuters withdrew public RSS in
  June 2020**; **PA Media is subscription-only, no public feeds**; regional press (Reach,
  Newsquest) still publishes working RSS (headlines/one-line summaries) with no permissive
  reuse terms.
- **Controlling UK precedent: NLA v Meltwater (2009–2014)** — headlines can be independent
  copyright works; fair dealing does **not** cover commercial media monitoring; the NLA
  licence regime is the established compliance route if the tool ever becomes a
  clipping-service substitute.
- **Fair dealing supports the RoR drafting use case narrowly**: quoting passages in a
  right-of-reply letter fits CDPA s.30(1ZA) (quotation) and arguably s.30(2) (reporting
  current events). **Long-term full-text storage is a different, weaker case** (s.29A TDM
  covers only non-commercial research, not redistribution). Strongest architectural
  precedent (Media Cloud): ingest full text via RSS internally, expose only metadata +
  derived features + URLs externally.

Recommendations to consider (the decision belongs to
[07-source-selection.md](07-source-selection.md), now unblocked): tier sources
green/amber/red by terms; store minimally (metadata + short excerpts + URL), link
generously; keep full-text archiving off by default; embed excerpts rather than whole
articles; named honest User-Agent respecting robots.txt; per-source terms register; NLA
licence only if it becomes a monitoring *service*; legal review before any commercial
offering or full-text redistribution.

