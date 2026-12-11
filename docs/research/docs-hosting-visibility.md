# Documentation hosting options and repo visibility

**Date:** 2026-12-11
**Ticket:** [20-docs-clarity-rewrite.md](../../.scratch/wayfinder/tickets/20-docs-clarity-rewrite.md) follow-up (research; the docs-hosting and visibility decisions themselves stay with Tariq)
**Scope:** Facts gathered from primary vendor docs and pricing pages (GitHub, Netlify, Cloudflare, Vercel, GitLab, Railway, Fly.io, Render, Neon, Supabase) as of 2026-12-11, plus GitHub's own open-source pre-launch guidance. No decision is made here.

---

## Facts for the decision

### 1. GitHub Pages on a private repo: what each plan allows

GitHub's plans doc ([GitHub's plans](https://docs.github.com/en/get-started/learning-about-github/githubs-plans)) states the availability plainly:

- **GitHub Free (personal accounts):** "GitHub Pages in **public repositories**" only.
- **GitHub Pro (individual, $4 USD/month per [github.com/pricing](https://github.com/pricing)):** private repositories gain "Advanced tools and insights", among them **GitHub Pages** — but the doc carries an explicit note: *"To publish a GitHub Pages site privately, you need to have an organization account. Additionally, your organization must use GitHub Enterprise Cloud."*
- **GitHub Team ($4 USD/user/month):** same list as Pro — Pages included in private repos, with the same Enterprise Cloud note for *privately-accessible* Pages.
- **GitHub Enterprise Cloud ($21 USD/user/month):** required for Pages sites that are themselves access-controlled (private sites) on private repos.

Reading the three together: on GitHub Pro or Team you can publish Pages **from a private repo**, but the resulting site is still **public on the open internet**. Making the Pages *site itself* private (visitors must be authenticated) requires an org on Enterprise Cloud. GitHub's publishing-source doc warns about this directly:

> "GitHub Pages sites are publicly available on the internet, even if the repository for the site is private (if your plan or organization allows it)."
> — [Configuring a publishing source](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site)

Also relevant to a private-repo Pages deploy: standard GitHub-hosted Actions runners are **free for public repositories only**; private-repo Actions draws down the plan's included compute ($12/month of compute on Free personal, $18 on Pro; see [GitHub's plans](https://docs.github.com/en/get-started/learning-about-github/githubs-plans)). A single docs rebuild per push would sit comfortably inside either allowance.

**Net effect for the cheapest path:** the absolute-cheapest free route to public docs from a *private* repo is **not** GitHub Pages — it is one of the third-party static hosts below (Cloudflare Pages / Netlify / Vercel / Render, all of which connect to private GitHub repos on their free tiers). The cheapest *GitHub-native* route is GitHub Pages pointed at a public repo (free), or a public docs mirror repo.

### 2. Netlify free tier (credit-based plans, since Sept 2025)

Netlify moved **all new accounts** to credit-based pricing on **4 September 2025** ([Billing docs](https://docs.netlify.com/manage/billing/billing-for-credit-based-plans/credit-based-pricing-plans/); the old Starter/Pro tiers are "Legacy" for accounts created earlier).

From [Netlify pricing](https://www.netlify.com/pricing/) and the credit-based plans doc:

| | Free |
| --- | --- |
| Price | $0 forever |
| Monthly credits | **300 credits/month, hard limit** (no auto-recharge possible) |
| Production deploys | 15 credits each → ~20 production deploys/month |
| Web bandwidth | 20 credits/GB → 15 GB/month |
| Web requests | 2 credits/10k requests → 1.5M requests/month |
| Functions/DB compute | 10 credits/GB-hour → 30 GB-hours/month |
| Projects | 500 projects |
| Concurrent builds | 1 |
| Custom domains + SSL | included |
| Deploy previews | unlimited (free, unmetered) |
| Private repo deploy | **Yes on Free** for personal/individual repos — "Git Contributors can commit to project through public/open source repositories: ✓, unlimited". Deploying from *organization-owned* private repos requires Pro. |

Usage rates from [credit-based plans doc](https://docs.netlify.com/manage/billing/billing-for-credit-based-plans/credit-based-pricing-plans/). A docs site rebuilt a handful of times a week, delivering well under 1 GB/month, fits comfortably in 300 credits (~20 deploys, ~15 GB traffic) — but the hard limit means a spike (e.g. many one-click rebuilds in a day) pauses deploys until the next cycle. Paid tiers: **Personal $9/month** (1,000 credits), **Pro $20/month** (3,000+ credits, org private repos).

### 3. Cloudflare Pages and Workers static assets (free tier)

Cloudflare has two relevant products. **Cloudflare Pages** is the classic static-site host; **Workers static assets** is the newer model Cloudflare is steering toward ("If you need to host more than 100 sites, use Workers for Platforms… or Workers Static Assets" — [Pages limits](https://developers.cloudflare.com/pages/platform/limits/)).

**Cloudflare Pages free tier** ([Limits](https://developers.cloudflare.com/pages/platform/limits/), page dated 2026-11-28):

| Limit | Free |
| --- | --- |
| Builds per month | **500** |
| Concurrent builds | 1 |
| Build timeout | 20 minutes |
| Files per site | 20,000 |
| Max file size | 25 MiB |
| Custom domains | 100 per project |
| Projects | 100 per account |
| Deployment retention | 30 days (100 most recent kept) |
| Bandwidth | **unlimited** (not mentioned as a limit; Pages serving is free/unmetered) |

- Connects to **private GitHub repos** out of the box on the Free plan (Cloudflare's Pages docs explicitly note Pages sites "can be managed… for both public and private repositories"; the Git integration authorizes the repo).
- Deploy from CLI (`wrangler pages deploy`) also works if Git integration is undesirable.

**Workers static assets** ([Static assets](https://developers.cloudflare.com/workers/static-assets/), [Billing and limitations](https://developers.cloudflare.com/workers/static-assets/billing-and-limitations/)):

- **"Requests to static assets are free and unlimited"**; asset storage is free.
- Only *Worker script* invocations (SSR, `run_worker_first` routes) bill against Workers' free request allowance (100k/day on Free).
- Free plan: 100 Workers per account ([Workers limits](https://developers.cloudflare.com/workers/platform/limits/#number-of-workers)).

**Net effect:** Cloudflare Pages free is currently the most generous static option (500 builds/month, unlimited bandwidth, private-repo support, no credit exhaustion model).

### 4. Other free static-hosting options

| Option | Viability in one line |
| --- | --- |
| **GitHub Pages + public docs mirror repo** | Free, zero extra vendor; GitHub's own recommendation pattern for open-source project sites ([What is GitHub Pages?](https://docs.github.com/en/pages/getting-started-with-github-pages/what-is-github-pages)) — but requires publishing docs to a second *public* repo, meaning the docs source is public even while the code stays private. |
| **Vercel Hobby** | Free, private-repo deploys supported; 100 GB Fast Data Transfer and 1M CDN requests/month ([Hobby plan docs](https://vercel.com/docs/plans/hobby)), 100 deployments/day; personal/non-commercial use framing. |
| **Render static sites** | Free to deploy, unlimited sites on Hobby workspace, 5 GB/month included outbound bandwidth then $0.15/GB ([Render pricing](https://render.com/pricing), [free docs](https://render.com/docs/free)); deploys from private GitHub repos. |
| **GitLab Pages** | Free on every GitLab.com tier including private projects, but GitLab.com-hosted Pages are public ("If you're using GitLab.com, your website is publicly available" — [GitLab Pages](https://docs.gitlab.com/user/project/pages/)); 1 GB max site size; only worth it if the repo ever moves to GitLab. |

### 5. Cheapest real demo hosting (FastAPI + Postgres + pgvector)

All figures from vendor pricing pages, December 2026.

| Provider | Free/cheapest tier for a small demo | Postgres included? | pgvector on free tier? |
| --- | --- | --- | --- |
| **Railway** | Free: $0/month, **$5 of usage credits/month**, no card. Services sleep after 5–10 min without outbound traffic. Max 1 vCPU / 0.5 GB per service, 1 project, 3 services. One-click Postgres included; **managed databases start on Hobby ($5/mo)** ([Railway pricing](https://railway.com/pricing)) | Postgres image on Free, but 0.5 GB max volume | Postgres image ships with extensions; pgvector installable on the image (the `railway-transport/postgres` image includes it). On Free, volume cap is 500 MB |
| **Fly.io** | Free: $0/mo, **$5 of usage/month** (card required); 1 shared-cpu-1x·256MB machine ≈ $2.19/mo → fits in $5 with room for a small DB ([Fly pricing](https://fly.io/pricing)) | **Managed Postgres Developer plan: $4/month** — two 256MB nodes with failover, up to 5 GB storage, pauses after 15 min idle ([Fly pricing](https://fly.io/pricing)) | Not stated on the pricing page for the $4 Developer tier; Fly's Managed Postgres docs list supported extensions — pgvector is included in Fly's Postgres image family, but verify the extension list for the Developer plan before relying on it |
| **Render** | Hobby workspace: **free web service (512 MB)** + **free Postgres (256 MB, 1 GB storage)** — but free Postgres **expires 30 days after creation** and free web services spin down after 15 min idle (~1 min cold start) ([Render free docs](https://render.com/docs/free), [pricing](https://render.com/pricing)) | Yes (with the 30-day expiry caveat) | Not documented for the free Postgres plan; Render's paid Postgres supports extensions — verify pgvector before committing |
| **Neon** | **Free plan is permanent, not a trial**, no card: 100 projects, **100 CU-hours/project/month**, 1 GB storage/project, 5 GB egress/project, scale-to-zero after 5 min ([Neon pricing](https://neon.com/pricing)) | Yes (serverless Postgres) | **Yes — explicitly**: "All plans include… Postgres extensions (pgvector, PostGIS, TimescaleDB, and more)"; Neon's pgvector docs list pgvector 0.8.7 available on **all plans** (see also existing research note [embedding-options.md](embedding-options.md), which recorded Neon 0.8.7 on all plans) |
| **Supabase** | Free: $0/month, 2 active projects, **500 MB database**, 5 GB egress, **projects pause after 1 week of inactivity** ([Supabase pricing](https://supabase.com/pricing)) | Yes | **Yes — explicitly**: `create extension vector` documented for every project, with AI & Vector guides ([Supabase pgvector docs](https://supabase.com/docs/guides/database/extensions/pgvector)) |

**Key pgvector finding for the decision:** of the genuinely-free-forever Postgres options, **Neon** (100 CU-hrs/mo, 1 GB, pauses on quota not inactivity) and **Supabase** (500 MB, pauses after 1 week idle) both explicitly support pgvector on their free tiers, confirmed by each vendor's own docs. Railway's $5 free credits and Fly's $5/month can host a tiny app + DB but with the tightest compute ceilings (0.5 GB RAM / 256 MB DB respectively); Render's free Postgres expiring after 30 days makes it a poor fit for a standing demo. For a FastAPI + Postgres + pgvector demo left running for evaluators, Neon Free + a $0 host for the API (or Fly's $5 free compute running the API against Neon) is the combination that survives inactivity without expiry.

### 6. Pre-publication checklist for open-sourcing a repo

GitHub's own open-source guide, [Starting an Open Source Project](https://opensource.guide/starting-a-project/), ends with a "pre-launch checklist" that includes:

- **Documentation:** LICENSE file with an open source license; README; CONTRIBUTING guidelines; code of conduct; name checked against trademarks and existing projects; issue queue organized and labeled.
- **Code:** "There are **no sensitive materials in the revision history, issues, or pull requests** (for example, passwords or other non-public information)."
- **People:** for individuals, understand your employer's IP/open-source policies; for companies, legal review, an announcement plan, someone committed to community management, and at least two people with admin access.

**Secret scanning tools** (primary sources):

- **GitHub secret scanning** ([About secret scanning](https://docs.github.com/en/code-security/secret-scanning/about-secret-scanning)): scans the **entire Git history on all branches** for hardcoded credentials, plus issues/PRs/Discussions/wikis; free and **automatic for public repositories**; for org-owned private repos it requires the paid GitHub Secret Protection add-on on Team or Enterprise. Partner program auto-revokes detected third-party secrets. Practical implication: a repo can be made public first and scanned by GitHub for free afterwards, but rotating any leaked secret before the flip is the only safe order.
- **gitleaks** ([github.com/gitleaks/gitleaks](https://github.com/gitleaks/gitleaks), MIT): local/CI scanner over full git history (`gitleaks git`), pre-commit hook, GitHub Action; rule config in `.gitleaks.toml`, ignore via `.gitleaksignore`. ~31.7k stars. The maintainer notes it is "feature complete" — future releases are security patches only.
- **TruffleHog** ([github.com/trufflesecurity/trufflehog](https://github.com/trufflesecurity/trufflehog), AGPL-3.0): 800+ detectors with **active credential verification** (attempts a real API login to confirm a found secret is live), scans git, GitHub, filesystem, S3, Docker images, and more; GitHub Action available. ~30k stars.
- Running one of gitleaks/TruffleHog across the full history before flipping visibility is the standard practice implied by GitHub's checklist wording ("no sensitive materials in the revision history") — the working tree being clean is not sufficient, since deleted-but-historical secrets remain in git objects.

**Internal planning notes:** GitHub's guide does not prescribe a rule for internal docs. The relevant fact from the guide's checklist is that the *revision history, issues, and pull requests* are all in scope for the sensitivity review — anything a public visitor can see (including this repo's `.scratch/wayfinder/` decision log and `docs/research/` notes) should be read with that lens. What ships versus what is excluded is a judgement for the visibility decision, not a fact this note can supply.

---

## Sources

- GitHub — [GitHub's plans](https://docs.github.com/en/get-started/learning-about-github/githubs-plans) (Pages on private repos: Pro/Team with Enterprise Cloud note for private sites)
- GitHub — [Pricing](https://github.com/pricing) (Free $0; Team $4/user/mo; Enterprise $21/user/mo)
- GitHub — [What is GitHub Pages?](https://docs.github.com/en/pages/getting-started-with-github-pages/what-is-github-pages)
- GitHub — [Creating a GitHub Pages site](https://docs.github.com/en/pages/getting-started-with-github-pages/creating-a-github-pages-site) (Free plan requires public repo; Actions free for public repos only)
- GitHub — [Configuring a publishing source for your GitHub Pages site](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site) ("publicly available… even if the repository is private")
- Netlify — [Pricing](https://www.netlify.com/pricing/) (Free 300 credits; Personal $9; Pro $20; credit costs)
- Netlify — [Credit-based pricing plans](https://docs.netlify.com/manage/billing/billing-for-credit-based-plans/credit-based-pricing-plans/) (300 credits/mo hard limit; Sept 4 2025 switch; feature tables)
- Cloudflare — [Pages limits](https://developers.cloudflare.com/pages/platform/limits/) (500 builds/mo free, 20k files, page dated 2026-11-28)
- Cloudflare — [Workers static assets](https://developers.cloudflare.com/workers/static-assets/) and [billing and limitations](https://developers.cloudflare.com/workers/static-assets/billing-and-limitations/) (asset requests free and unlimited)
- Vercel — [Hobby plan](https://vercel.com/docs/plans/hobby) (100 GB transfer, 1M requests, 100 deploys/day)
- Render — [Pricing](https://render.com/pricing) and [Deploy for free](https://render.com/docs/free) (static sites free; free Postgres expires in 30 days; 750 free instance hours)
- GitLab — [GitLab Pages](https://docs.gitlab.com/user/project/pages/) (all tiers, private projects, public sites on gitlab.com, 1 GB limit)
- Railway — [Pricing](https://railway.com/pricing) (Free $5/mo credits, sleeps, one-click Postgres, 500 MB volume; Hobby $5)
- Fly.io — [Pricing](https://fly.io/pricing) (Free $5/mo usage; Managed Postgres Developer $4/mo; machine prices)
- Neon — [Pricing](https://neon.com/pricing) (Free permanent, 100 CU-hours/project, 1 GB, pgvector on all plans)
- Supabase — [Pricing](https://supabase.com/pricing) (Free: 500 MB, 2 projects, 1-week inactivity pause)
- Supabase — [pgvector docs](https://supabase.com/docs/guides/database/extensions/pgvector) (`create extension vector` on any project)
- GitHub — [About secret scanning](https://docs.github.com/en/code-security/secret-scanning/about-secret-scanning) (free/automatic on public repos; full-history scan)
- gitleaks — [repository/README](https://github.com/gitleaks/gitleaks)
- TruffleHog — [repository/README](https://github.com/trufflesecurity/trufflehog)
- GitHub — [Open Source Guides: Starting an Open Source Project](https://opensource.guide/starting-a-project/) (pre-launch checklist: LICENSE/README/CONTRIBUTING/CODE_OF_CONDUCT; "no sensitive materials in the revision history")
