# Ingestion legal and technical constraints: RSS vs scraping

**Date:** 2026-12-10
**Ticket:** [04-ingestion-legal.md](../../.scratch/wayfinder/tickets/04-ingestion-legal.md)
**Feeds decision:** [06-source-selection.md](../../.scratch/wayfinder/tickets/07-source-selection.md) (source selection)
**Status:** Research note only — the decision is not made here.
**Caveat:** This is desk research, not legal advice. Anything with material risk (especially anything resold or used commercially at scale) should get a proper legal review.

---

## Facts for the decision

1. **RSS ingestion and HTML scraping are legally and practically different activities.** An RSS feed is a publisher's deliberate machine-facing distribution channel, usually with an express (or implied) licence to fetch, parse, and display it. Fetching article HTML with a crawler is not licensed by anything except implicit public access, and for most major UK outlets it is expressly prohibited by robots.txt comments and/or terms of use. **RSS-first is both the safer legal posture and the more reliable engineering one** (feeds don't break when layouts change).

2. **Major UK outlets' robots.txt now explicitly forecloses scraping and AI/TDM use**, independent of copyright analysis:
   - **BBC** ([bbc.co.uk/robots.txt](https://www.bbc.co.uk/robots.txt), fetched 2026-12-10): "No scraping, crawling, or systematic extraction of content", "No text and data mining", "No creating datasets from BBC content", "No using BBC content to create summaries for your own use", "No business use without permission". Blocks GPTBot, ClaudeBot, PerplexityBot, Google-Extended, meta-externalagent, etc. by name.
   - **Guardian** ([theguardian.com/robots.txt](https://www.theguardian.com/robots.txt), fetched 2026-12-10): "Any other uses are not permitted, incl. but not limited to: for large language models (LLMs), machine learning and/or artificial intelligence-related purposes… and/or for any commercial purposes. Contact licensing@theguardian.com." Blocks NewsNow, CCBot, ClaudeBot, PerplexityBot, meta-externalagent, Amazonbot, AhrefsBot, etc. by name. Publishes an [RSL licence file](https://theguardian.com/license.xml) permitting `ai-train ai-input` only via paid subscription licensing.
   - **Reuters** ([reuters.com/robots.txt](https://www.reuters.com/robots.txt), fetched 2026-12-10): "Collection of content, data and/or information from reuters.com through automated means is prohibited unless you have prior written consent from Reuters…". `User-agent: *` → `Disallow: /`.

3. **RSS feed terms vary but are generally restrictive for anything beyond personal/internal display:**
   - **BBC** RSS: free, encouraged, but "personal and non-commercial purposes" with attribution ("BBC News"); BBC "reserve[s] the right to prevent the distribution of BBC News content". ([BBC News feeds help page](https://www.bbc.com/news/10628494))
   - **Guardian**: full-text RSS plus the **Open Platform Content API** — free developer key is explicitly for **non-commercial** use (500 calls/day, 1 call/sec, article text access); commercial use (including text-and-data-mining and generative-AI training use) requires a **paid commercial key**. ([Open Platform access page](https://open-platform.theguardian.com/access/))
   - **Google News RSS** (a common shortcut for monitoring tools): its own embedded notice says it is "made available solely for the purpose of rendering Google News results within a personal feed reader for personal, non-commercial use. Any other use of the feed is expressly prohibited." Building a monitoring product on it is outside those terms.
   - **Agencies (PA Media, Reuters, AP)**: no meaningful public feeds. **PA** is a licensed newswire — content is sold via subscription and there is no public RSS; PA's parent group actively enforces image/content licensing ([pressarea.com T&Cs](https://www.pressarea.com/pamedia/terms_and_conditions)). **Reuters** killed public RSS in June 2020; **AP** restricts feeds to "personal, non-commercial use" and prohibits storage except for personal/non-commercial use.

4. **Regional press (Reach, Newsquest, National World) does still publish RSS** — Reach titles at `?service=rss` (25 items), Newsquest titles at `/news/rss/` (50 items) — but with no generous reuse terms; headline-only or one-line summaries in most cases. ([HushRead UK RSS survey](https://hushread.com/blog/uk-news-rss-feeds))

5. **The NLA v Meltwater litigation (2009–2014) is the controlling UK precedent for media monitoring**: the courts held that (a) headlines can be independent copyright works, (b) text extracts (headline + opening sentence + "hit" sentence) can be substantial enough to infringe, (c) end-users of commercial monitoring services need a licence, and (d) fair dealing does **not** cover commercial media monitoring. The Copyright Tribunal approved the NLA Web Database Licence / Web End User Licence scheme. ([Wikipedia: NLA media access](https://en.wikipedia.org/wiki/NLA_media_access); [IFRRO summary of Court of Appeal ruling](https://ifrro.org/page/article-detail/uk-court-of-appeal-ruling-in-nla-v-meltwater-case-1697)). A licensing regime for PR/monitoring use of UK newspaper web content exists and is actively enforced; internal advocacy use is a smaller-scale case but the direction of travel is clear.

6. **Fair dealing (UK, CDPA 1988) offers narrow, purpose-listed exceptions** — s.29 (non-commercial research/private study), s.29A (TDM for non-commercial research only), s.30(1) (criticism/review), s.30(1ZA) (quotation), s.30(2) (reporting current events, not photographs), s.30A (parody). There is no general "fair use" catch-all. **Quoting short passages of a news article in a right-of-reply letter to that outlet is a strong candidate for the s.30(1ZA) quotation exception** (work made available to the public; no more taken than necessary; sufficient acknowledgement) and arguably s.30(2) (reporting current events) — but **storing full article text long-term in a database is a different and weaker case**, especially for a commercial or non-research purpose.

7. **Open-source precedent (Media Cloud, Berkman Klein / MIT Media Lab) supports the architecture implied by the above**: ingest via RSS/sitemaps at scale, but **share only metadata, derived features, and links — not full article text** — "Media Cloud is limited by copyright restrictions from sharing the full text of news articles with external partners". ([Media Cloud paper, arXiv 2104.03702](https://arxiv.org/html/2104.03702v3); [mediacloud/backend](https://github.com/berkmancenter/mediacloud))

---

## Detail: who offers RSS, and on what terms

| Source | Public RSS? | Key terms / notes |
|---|---|---|
| **BBC News / Sport** | Yes, extensive ([feeds list](https://www.bbc.com/news/10628494)) | Free; "personal and non-commercial purposes"; attribution required ("BBC News"); no logo/trademark use; BBC reserves right to withdraw. Business use requires permission ([BBC — can I use BBC content for my business?](https://www.bbc.co.uk/usingthebbc/terms/can-i-use-bbc-content-for-my-business/)) |
| **Guardian** | Yes, full text RSS ([RSS index](https://www.theguardian.com/rss)) plus Open Platform API ([docs](https://open-platform.theguardian.com/documentation/)) | RSS free to fetch; API developer key non-commercial (500 calls/day); commercial key paid, covers TDM/GenAI; [terms](https://www.theguardian.com/open-platform/terms-and-conditions) restrict storage (historically "store for up to 24 hours" — retraction risk, per [Simon Willison's notes](https://simonwillison.net/2009/Mar/10/openplatform)) |
| **Reach plc** (Mirror, Express, MEN, WalesOnline, Liverpool Echo…) | Yes, `?service=rss` on title domains | 25-item feeds, headline/one-line summaries; no permissive reuse terms published; covered by NLA for licensing |
| **Newsquest** (Herald, York Press, ~200 regional titles) | Yes, `/news/rss/` | 50-item feeds; same pattern as Reach |
| **National World** (regional network) | Varies by title | Check per-title; typically `/rss/` or `/news/rss/` |
| **PA Media** (national agency) | **No** | Subscription newswire; media-monitoring uses licensed through PA / NLA channels |
| **Reuters** | **No** (public feeds withdrawn June 2020) | robots.txt prohibits all automated collection absent written consent; licensed access via Reuters Connect |
| **AP** | Limited, personal-use only | Terms prohibit commercial use, redistribution, and computer storage outside personal/non-commercial use ([example AP ToS text](https://www.lex18.com/associated-press-terms-of-use)) |
| **Google News RSS** | Yes (`news.google.com/rss/...`) | Embedded notice: "personal feed reader… personal, non-commercial use. Any other use of the feed is expressly prohibited." |

## Detail: robots.txt / ToS — RSS vs scraping

- **robots.txt is advisory, not an access control** (RFC 9309: "These rules are not a form of access authorization"). But ignoring it is (a) evidence of notice of the operator's wishes, (b) a factor in breach-of-contract/trespass-to-chattels analysis, and (c) a fast route to IP bans, WAF blocks, or C&D letters. ([RFC 9309](https://www.rfc-editor.org/rfc/rfc9309.html); [WebcrawlerAPI overview](https://webcrawlerapi.com/blog/web-scraping-ethics))
- **Modern UK broadcaster/publisher robots.txt files use free-text comments as quasi-terms** — BBC and Guardian both embed binding-sounding statements ("No scraping…", "Contact licensing@…") above the directives. Treat these comments as part of the outlet's stated terms, not decoration.
- **RSS fetching is usually permitted by robots.txt** (feed URLs are typically not disallowed), and — more importantly — a feed is an *invitation* to machine-read, where an HTML page is not. The distinction is the licence implied by publishing a feed, not the robots.txt lines themselves.
- **ToS click/browse-wrap** matters more than robots.txt for legal risk; for outlets whose ToS forbid automated access even to public pages, systematic scraping creates contract risk on top of copyright.

## Detail: open-source precedents

- **Media Cloud** (Berkman Klein Center / MIT Media Lab, open source, [github.com/berkmancenter/mediacloud](https://github.com/berkmancenter/mediacloud)): the most direct precedent. Ingests ~1M stories/day from ~50–60k sources via RSS/Atom/sitemaps. Stores full text **internally** for indexing, but the public API exposes **metadata, extracted features (tags, themes, counts), and URLs — not article text**, explicitly citing copyright. Architectural takeaway: *full-text storage for internal computation + external sharing of derived data only*.
- **Common Crawl News Crawl** ([overview](https://github.com/free-news-api/news-crawlers)): large-scale news crawling distributed as WARC archives — a reminder that bulk news-text datasets exist but are generally **not** safe to redistribute onward for text reuse.
- **Newspaper3k / Newspaper4k**, **feedfinder/feed_seeker**, **rss2email**, **FiveFilters Feed Creator**: permissive-licence tools that assume the *operator* of the tool bears the legal/compliance burden; most READMEs carry "check robots.txt and ToS" disclaimers rather than doing it for the user.
- **Commercial news APIs** (Event Registry/NewsAPI.ai, NewsAPI.org, GNews, Webz.io): uniformly prohibit redistribution of article text and republishing full content — i.e., even APIs that *give* you full text do not licence you to reuse it. ([Event Registry terms](https://eventregistry.org/terms))
- **GDELT** ([gdeltproject.org](https://www.gdeltproject.org/)): explicitly generous terms — "unlimited and unrestricted use for any academic, commercial, or governmental use" for the *dataset* (citations required), but provides only metadata + links, not publisher article text. Good pattern: **the monitoring platform's own output is licensed freely; the publisher's text is not**.

## Detail: fair dealing / fair use for storing and quoting (UK focus)

The relevant provisions of the CDPA 1988:

- **s.29** — fair dealing for non-commercial research or private study.
- **s.29A** — fair dealing for **text and data mining for non-commercial research**, with lawful access and sufficient acknowledgement. Does **not** authorise redistribution of mined content; contract terms purporting to prevent TDM are unenforceable for this exception, but the exception only applies to *non-commercial* research. ([UK IPO guidance](https://www.gov.uk/guidance/exceptions-to-copyright); [Bristows explainer](https://www.bristows.com/news/the-text-and-data-mining-copyright-exception-in-the-uk-for-the-sole-purpose-of-research-for-a-non-commercial-purpose-what-does-it-cover))
- **s.30(1)** — criticism or review, with sufficient acknowledgement.
- **s.30(1ZA)** — **quotation**: work made available to the public, use "no more than required" by the purpose, sufficient acknowledgement where practicable.
- **s.30(2)** — reporting current events, with acknowledgement (not photographs).

Application to a right-of-reply drafting assistant:

- **Quoting article passages in the RoR letter itself** — strong fit for s.30(1ZA) quotation and/or s.30(2) reporting-current-events, provided (a) quotes are proportionate to the point being answered, (b) attribution is clear, (c) the use is genuinely to respond to/critique the reporting, not to decorate. Right-of-reply letters are sent *to the outlet*, which strengthens the criticism/review framing further.
- **Displaying quotes back to the user while drafting** — same analysis; the drafting assistant is instrumental in producing a quotation/criticism work.
- **Storing full article text long-term in Postgres/pgvector** — not obviously covered by any exception if the platform is commercial or the research exception doesn't fit. Media Cloud's approach is instructive: full text internally, derived metadata outward. Risk mitigation is to store the **minimum text necessary** (headline, standfirst, targeted excerpts/embedding chunks with a re-fetchable URL) rather than whole articles where possible.
- **Embeddings of article text** — legally untested territory; arguably closer to "derived metadata" than reproduction, but conservatively treat embedding chunks as copies for storage-limit purposes.
- **Commercial monitoring at scale** would push toward an **NLA media access licence** (Business / Web End User / MMO licences). For a small advocacy-focused tool operating on RSS + links + short quotes, this is unlikely to be the entry point, but it is the standard reference point if the platform grows into a clipping-service substitute.

---

## Recommendations to consider

*(for the source-selection decision in [06-source-selection.md](../../.scratch/wayfinder/tickets/07-source-selection.md) — not decided here)*

1. **Adopt an "RSS-first, scraping-last" source policy.** Ingest via publisher RSS/Atom feeds and sitemaps; do not build an HTML-crawling pipeline for outlets whose robots.txt or ToS prohibit it (currently: BBC, Guardian, Reuters, most large nationals).
2. **Tier sources by terms:**
   - *Tier A (green)* — outlets with public RSS and no conflicting reuse terms; ingest and store headline + snippet + URL + timestamp.
   - *Tier B (amber)* — outlets with RSS but restrictive terms (BBC, Guardian, regional press): fetch the feed, store metadata + short excerpts only; link out to the original; do not build a full-text archive.
   - *Tier C (red)* — outlets whose robots.txt/ToS prohibit automated access to pages (BBC pages, Guardian pages, Reuters): use only their RSS feed (where offered) for metadata; do not fetch article pages without permission; consider the Guardian's paid Open Platform commercial key if Guardian full text becomes material.
3. **Store minimally, link generously.** Default storage: title, byline, outlet, URL, published timestamp, and (at most) short excerpts needed for matching/quoting. Keep full-text storage off by default; if embeddings are needed, embed excerpts rather than whole articles.
4. **For RoR drafting, quote with attribution and proportionality** — s.30(1ZA)/s.30(2) fair dealing framing — and always include the source URL in the generated letter.
5. **Identify the crawler honestly**: a descriptive User-Agent (e.g. `RightOfReplyBot/0.1 (+https://…/bot)`) that respects robots.txt and `Crawl-delay` keeps the platform on the right side of both the RFC and counterparty goodwill.
6. **Maintain a per-source terms register** (outlet → feed URL → robots.txt hash/date → ToS summary → tier) so a future change (e.g. a new AI-crawler disallow) can be triaged mechanically rather than rediscovered.
7. **If usage expands toward a clipping/monitoring service** (as opposed to an internal drafting aid), budget for an **NLA media access licence** and/or per-publisher agreements before scaling ingestion.
8. **Get a proper legal review** before (a) any commercial offering, (b) storing or redistributing full article text, or (c) making stored content visible to other organisations.

---

## Sources

- BBC News RSS help — https://www.bbc.com/news/10628494
- BBC robots.txt — https://www.bbc.co.uk/robots.txt
- BBC business use of content — https://www.bbc.co.uk/usingthebbc/terms/can-i-use-bbc-content-for-my-business/
- Guardian Open Platform access tiers — https://open-platform.theguardian.com/access/
- Guardian Open Platform documentation — https://open-platform.theguardian.com/documentation/
- Guardian robots.txt — https://www.theguardian.com/robots.txt
- Guardian RSL licence file — https://theguardian.com/license.xml
- Simon Willison, notes on Guardian Open Platform (storage/retraction risk) — https://simonwillison.net/2009/Mar/10/openplatform
- Reuters robots.txt — https://www.reuters.com/robots.txt
- Reuters RSS withdrawal (2020) — https://www.fivefilters.org/2021/reuters-rss-feeds
- AP terms of use (representative syndicated copy) — https://www.lex18.com/associated-press-terms-of-use
- AP RSS personal/non-commercial terms (Stack Overflow quote of original AP feed terms) — https://stackoverflow.com/questions/158943/what-are-the-legalities-of-repackaging-others-rss-feeds-into-a-new-presentation
- UK regional RSS availability survey — https://hushread.com/blog/uk-news-rss-feeds
- PA Media / pressarea T&Cs — https://www.pressarea.com/pamedia/terms_and_conditions
- Google News RSS restriction — https://worldnewsapi.com/guides/google-news-rss-feed (quoting the feed's embedded notice)
- NLA media access — https://en.wikipedia.org/wiki/NLA_media_access
- PRCA v NLA / CJEU temporary-copy ruling — https://en.wikipedia.org/wiki/Public_Relations_Consultants_Association_(PRCA)_v_The_Newspaper_Licensing_Agency_(NLA)
- NLA Court of Appeal ruling summary (headlines as literary works; end-user licences) — https://ifrro.org/page/article-detail/uk-court-of-appeal-ruling-in-nla-v-meltwater-case-1697
- NLA PR Client Services Licence (2023/2026) — https://www.nlamediaaccess.com/wp-content/uploads/2026/04/PR-Client-Services-Licence-2026.pdf
- CDPA 1988 fair dealing overview — https://en.wikipedia.org/wiki/Fair_dealing_in_United_Kingdom_law
- UK JournoHub fair-dealing case law summary (s.30(1ZA) quotation) — https://www.ukjournohub.com/law/copyright-fair-dealing-case-law-uk
- Channel 4 fair-dealing guidelines — https://www.channel4.com/4compliance/legal-considerations/fair-dealing-and-copyright-guidelines
- UK s.29A TDM exception (Bristows) — https://www.bristows.com/news/the-text-and-data-mining-copyright-exception-in-the-uk-for-the-sole-purpose-of-research-for-a-non-commercial-purpose-what-does-it-cover
- UK s.29A TDM exception (Plety, incl. 2026 position) — https://plety.net/about/compliance/text-and-data-mining-and-ai-training-uk
- Media Cloud (RSS-based ingestion; copyright limits on sharing text) — https://arxiv.org/html/2104.03702v3 and https://github.com/berkmancenter/mediacloud
- Media Cloud FAQ (ingestion via RSS/sitemaps) — https://www.mediacloud.org/documentation/faqs
- Event Registry / NewsAPI.ai terms (no redistribution of article text) — https://eventregistry.org/terms
- GDELT terms — https://www.gdeltproject.org/
- RFC 9309 (Robots Exclusion Protocol) — https://www.rfc-editor.org/rfc/rfc9309.html
- robots.txt legal weight overview — https://webcrawlerapi.com/blog/web-scraping-ethics
