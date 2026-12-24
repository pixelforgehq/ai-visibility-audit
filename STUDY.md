# How visible are Egypt, UAE and global websites to AI answer engines?

**Dataset study run 2026-12-23 (UTC) with [ai-visibility-audit](https://github.com/pixelforgehq/ai-visibility-audit).** An audit was attempted on 200 curated, well-known public sites (60 Egypt-focused, 60 UAE-focused, 80 global), once each — 200 is the attempt count, not the readable sample (robots.txt determinable for 104, llms.txt for 115; see below). This is a curated sample, not a random or traffic-ranked one — quote it that way. Every number is measured from bytes those servers actually served during the run; failures and unknowns are counted and shown, never silently dropped or counted as absences.

Results were collected with ai-visibility-audit 0.4.0. Version 0.4.1 changes package metadata and description only, with no code change, so these results stand.

## Headline numbers (safe to quote, with denominators)

- **29.8% (31/104) [95% CI 22–39%] of sites fully block at least one AI crawler** in robots.txt (`Disallow: /` for that bot), among sites whose robots.txt state could be determined.
- Block **GPTBot**: 19.2% (20/104) [95% CI 13–28%]
- Block **ClaudeBot**: 24.0% (25/104) [95% CI 17–33%]
- Block **PerplexityBot**: 19.2% (20/104) [95% CI 13–28%]
- Block **Google-Extended**: 16.3% (17/104) [95% CI 10–25%]
- Block **OAI-SearchBot**: 10.6% (11/104) [95% CI 6–18%]
- Block **Claude-SearchBot**: 14.4% (15/104) [95% CI 9–22%]
- Block **CCBot**: 23.1% (24/104) [95% CI 16–32%]
- Block **Meta-ExternalAgent**: 20.2% (21/104) [95% CI 14–29%]
- Block **Bytespider**: 23.1% (24/104) [95% CI 16–32%]
- Block **Googlebot**: 1.0% (1/104) [95% CI 0–5%]
- Name ≥1 AI bot in robots.txt with some restriction: 36.5% (38/104)
- Name ≥1 AI bot explicitly at all: 43.3% (45/104)
- **No `/llms.txt`: 80.0% (92/115) [95% CI 72–86%]** of sites whose llms.txt state could be determined (404/410 or HTML fallback = absent; 401/403/transport failures excluded as unknown, not counted absent). Frame this as an adoption rate — 20.0% (23/115) serve one — not as a failing: llms.txt is a proposal, not a standard, and low adoption is the global norm.
  The 23 sites that do serve one: adobe.com, atlassian.com, bayut.com, bloomberg.com, cloudflare.com, coursera.org, dpworld.com, etsy.com, filgoal.com, github.com, jumeirah.com, lufthansa.com, notion.so, paypal.com, salesforce.com, shopify.com, stripe.com, target.com, vercel.com, virginmobile.ae, visitdubai.com, wordpress.org, youm7.com.
- **No JSON-LD structured data on the homepage: 51.0% (53/104) [95% CI 41–60%]** of homepages that loaded (HTTP 2xx).
- **No FAQPage schema: 99.0% (103/104) [95% CI 95–100%]** of homepages that loaded (HTTP 2xx).
- **No Organization/LocalBusiness entity schema: 70.2% (73/104) [95% CI 61–78%]** of homepages that loaded (HTTP 2xx).
- Audit score (homepage, /100): median **36.5**, mean 37.7, min 6.0, max 86.0 (n=104 loaded homepages). Bands: AI-native 0, Fully legible 3, AI-competitive 13, Partially visible 38, AI-invisible 50.

```text
block GPTBot             ██████░░░░░░░░░░░░░░░░░░░░░░░░  19.2%  (20/104)
block ClaudeBot          ███████░░░░░░░░░░░░░░░░░░░░░░░  24.0%  (25/104)
block PerplexityBot      ██████░░░░░░░░░░░░░░░░░░░░░░░░  19.2%  (20/104)
block Google-Extended    █████░░░░░░░░░░░░░░░░░░░░░░░░░  16.3%  (17/104)
block OAI-SearchBot      ███░░░░░░░░░░░░░░░░░░░░░░░░░░░  10.6%  (11/104)
block Claude-SearchBot   ████░░░░░░░░░░░░░░░░░░░░░░░░░░  14.4%  (15/104)
no llms.txt              ████████████████████████░░░░░░  80.0%  (92/115)
```

## Egypt vs UAE vs global

| Metric | Egypt | UAE | Global |
|---|---|---|---|
| Homepage loaded OK (HTTP 2xx) | 43.3% (26/60) | 45.0% (27/60) | 63.8% (51/80) |
| Fully block ≥1 AI crawler (robots.txt) | 9.1% (2/22) | 12.5% (3/24) | 44.8% (26/58) |
| Block GPTBot | 9.1% (2/22) | 8.3% (2/24) | 27.6% (16/58) |
| Block ClaudeBot | 9.1% (2/22) | 12.5% (3/24) | 34.5% (20/58) |
| Block PerplexityBot | 4.5% (1/22) | 8.3% (2/24) | 29.3% (17/58) |
| No /llms.txt | 92.3% (24/26) | 83.3% (25/30) | 72.9% (43/59) |
| No JSON-LD schema (loaded homepages) | 57.7% (15/26) | 51.9% (14/27) | 47.1% (24/51) |
| No FAQPage schema (loaded homepages) | 96.2% (25/26) | 100.0% (27/27) | 100.0% (51/51) |
| No entity schema (loaded homepages) | 73.1% (19/26) | 70.4% (19/27) | 68.6% (35/51) |
| Median score /100 | 30.5 (IQR 21.5–40.0, n=26) | 36.0 (IQR 18.5–53.7, n=27) | 38.5 (IQR 25.0–52.5, n=51) |

Denominators differ per row by design (see headline definitions). Regional subsamples are 60/60/80 attempted and smaller after unknowns, so regional gaps of a few points are within noise — the dataset carries the raw counts for anyone who wants confidence intervals per cell.

**Reconciliation:** the regional block counts sum to the headline — Egypt 2/22 + UAE 3/24 + global 26/58 = 31/104 (29.8%). "44.8%" is the global subset only (26/58), not the rest of the sample excluding Egypt (that would be 29/82 = 35.4%). Egypt's robots denominator (22) differs from its llms denominator (26) because the two states are determined independently per site (see exclusion breakdown below); neither is 60, and no regional percentage may be quoted as a share of all Egyptian/UAE websites.

**Readability differs sharply by group — the most likely explanation of any regional gap (recomputed from `study/dataset.csv`):** robots.txt was determinable for Egypt 22/60 (36.7%), UAE 24/60 (40.0%), global 58/80 (72.5%), total 104/200 (52%). And the excluded sites are plausibly the most blocking ones: 30 sites returned HTTP 403 for robots.txt, which usually means bot protection. So 29.8% (31/104) is a lower bound among readable sites, not an estimate for the full 200.

**Sector confound — regional gaps are descriptive only, not a geographic finding.** Among robots-determinable sites, blocking concentrates in news/media (15/28 = 53.6%; global news/media 13/13 vs Egypt 1/9 (Egypt news n=9 determinable, in this same line), UAE 1/6) and the global subset holds all 23 determinable tech sites (6/23 blocking) while Egypt/UAE have none determinable. Sector mix is not matched across regions, so do not publish "the world blocks, Egypt doesn't" or any language/geography conclusion from this table; publish the counts as a description of this curated sample only.

| Sector (robots-determinable) | Block ≥1 | Egypt | UAE | Global |
|---|---|---|---|---|
| news/media | 15/28 | 1/9 | 1/6 | 13/13 |
| commerce/services | 7/24 | 1/6 | 1/6 | 5/12 |
| tech | 6/23 | 0/0 | 0/0 | 6/23 |
| government | 1/12 | 0/1 | 0/6 | 1/5 |
| education | 1/10 | 0/3 | 0/4 | 1/3 |
| finance/telecom | 1/4 | 0/2 | 1/1 | 0/1 |
| travel/industry | 0/3 | 0/1 | 0/1 | 0/1 |

## Arabic-content homepages vs the rest

A homepage counts as Arabic-content when ≥500 Arabic characters are readable in its raw HTML (n=16 of 104 loaded homepages; other n=88). This measures the homepage as served to this client (many EG/UAE sites serve English by default or render Arabic via JS), not whether the site has an Arabic version.

| Metric | Arabic-content | Other |
|---|---|---|
| No /llms.txt (llms-known subset) | 84.6% (11/13) | 80.2% (65/81) |
| No JSON-LD schema | 43.8% (7/16) | 52.3% (46/88) |
| No FAQPage schema | 93.8% (15/16) | 100.0% (88/88) |
| Median score /100 | 43.4 (IQR 30.0–54.1, n=16) | 36.2 (IQR 23.3–48.9, n=88) |

**Small Arabic-content n (16) — suggestive only, do not headline an Arabic-vs-English gap from this table alone.**

## Median score by sector (loaded homepages only)

| Sector | Median score | n |
|---|---|---|
| tech | 42.5 (IQR 25.5–63.0, n=23) | 23 |
| commerce/services | 30.6 (IQR 21.6–49.2, n=18) | 18 |
| news/media | 49.7 (IQR 33.5–56.8, n=17) | 17 |
| government | 29.4 (IQR 23.2–46.9, n=14) | 14 |
| finance/telecom | 29.7 (IQR 19.0–38.5, n=11) | 11 |
| education | 37.5 (IQR 26.5–41.5, n=11) | 11 |
| travel/industry | 31.5 (IQR 17.8–38.8, n=10) | 10 |

## Highest and lowest homepage scores

Homepage only, one fetch sequence, one day — a low score means the homepage gives AI engines little machine-readable material, not that the whole site is invisible.

| Top 10 | Score | Region | Bottom 10 | Score | Region |
|---|---|---|---|---|---|
| atlassian.com | 86.0 | global | cu.edu.eg | 6.0 | EG |
| adobe.com | 82.5 | global | visitabudhabi.ae | 11.5 | UAE |
| wordpress.org | 79.0 | global | reddit.com | 11.7 | global |
| visitdubai.com | 72.5 | UAE | te.eg | 14.0 | EG |
| cloudflare.com | 72.0 | global | airarabia.com | 14.3 | UAE |
| worldbank.org | 68.2 | global | amazon.ae | 15.0 | UAE |
| stripe.com | 68.0 | global | amazon.eg | 15.0 | EG |
| bloomberg.com | 65.2 | global | whatsapp.com | 15.5 | global |
| thenationalnews.com | 64.5 | UAE | du.ae | 15.5 | UAE |
| youm7.com | 63.5 | EG | dubizzle.com | 15.5 | UAE |

## What actually happened during collection

- Attempted: 200. Outcomes: failed 43, http_error 53, ok 104.
- EG: failed 20, http_error 14, ok 26 (of 60); robots known 22, llms known 26.
- UAE: failed 15, http_error 18, ok 27 (of 60); robots known 24, llms known 30.
- global: failed 8, http_error 21, ok 51 (of 80); robots known 58, llms known 59.
- Homepage HTTP errors to the audit UA: HTTP 301 ×1, HTTP 401 ×4, HTTP 403 ×48.
- robots.txt determinable for 104/200; llms.txt determinable for 115/200 (rest: transport failure or 401/403/5xx — excluded from those denominators, listed per-row in `study/dataset.csv`).
- Exclusions by reason (recomputed from `study/dataset.csv`): robots unknown 96 = transport/no response 59, HTTP 403 30, HTTP 500 2, HTTP 200 but HTML fallback (not a robots file) 5. llms unknown 85 = not attempted/transport 45, HTTP 403 37, HTTP 401 1, HTTP 400 1, HTTP 500 1. The effective samples are therefore 104 (robots) and 115 (llms) of 200 attempted — any "200 sites" headline must carry those denominators in the same sentence.
- Tool parser vs corrected RFC 9309 parse disagreed on the blocked list for **8** sites (the count includes two sites where the shipped tool reported no blocked bots at all): bbc.com, washingtonpost.com, ft.com, reuters.com, bloomberg.com, figma.com, canva.com, ebay.com — all global news/tech/commerce. In all 8 the corrected RFC 9309 list (most-specific group replaces `*`) is a strict superset of the shipped tool's list; on washingtonpost.com and ebay.com the shipped tool reported none. Both lists are in the dataset (`blocked_bots` corrected, `blocked_bots_tool` as shipped). Headlines use corrected. This is a known shipped-parser limitation to fix in the tool, disclosed here rather than hidden.
  - **Worked example so readers can judge over- vs under-matching:** the governing rule is RFC 9309 most-specific group — a bot-specific group replaces `*` entirely — and "fully blocked" here means that applicable group has `Disallow: /` with no `Allow: /`. Narrow path Allows can still exist inside a counted group. Raw snippet, figma.com/robots.txt (re-fetched 2026-12-23; group unchanged in substance from the run): `User-Agent: GPTBot` / `Allow: /pricing/$` / `Allow: /pricing-faq/$` / `Disallow: /` (same shape for ClaudeBot). The corrected parse counts GPTBot and ClaudeBot as blocked for figma.com; the shipped tool's list omitted both (tool: Google-Extended, CCBot, Cohere-ai, Bytespider only). So "fully" in this study = root disallowed with at most narrow exceptions, not literally every URL — quote it with that definition.
- 21/104 loaded homepages had <100 words of raw-HTML text (JS shells / interstitials) — scored as served, since that is what a non-JS crawler receives.

## Methodology

- **Sample**: curated well-known domains across government, news/media, commerce/services, finance/telecom, education, travel/industry and tech; 60 Egypt-focused + 60 UAE-focused + 80 global. Region = primary market served, author-assigned. Full list with labels in `study/dataset.csv` / `study/run_study.py`. Not random, not traffic-ranked: do not call these 'the top 200 sites'.
- **Tool**: ai-visibility-audit, single-page mode, imported unmodified; live-bot test disabled (this study sends no spoofed AI-bot user-agents and adds no extra homepage fetches; the disabled check scores a neutral constant for every site, so rankings are unaffected but absolute scores differ from a full audit).
- **Requests/politeness**: at most 4 hosts concurrently, one stream per host, ≤4 unique URLs per site (homepage, robots.txt, llms.txt, llms-full.txt; llms files not attempted when homepage and robots both transport-failed — recorded unknown), honest audit user-agent, redirects followed. Transport errors are retried up to 3 attempts at 8s timeout (the tool ships 5; bounded here so dead hosts are not hammered — checks and scoring unmodified). Retries are necessary on this network path, where a single-attempt pilot the same day lost most EG/UAE homepages to TLS handshake timeouts (that pilot is superseded; do not quote it). No crawling, no sitemap mode, no form interaction.
- **Classifications**: 'fully blocks bot X' = applicable robots group (X-specific if present, else `*`) has `Disallow: /` without `Allow: /` (RFC 9309 most-specific-group rule). Partial restrictions recorded separately. llms.txt present = HTTP 2xx, non-HTML, non-empty; absent = 404/410, HTML SPA fallback, or empty; anything else = unknown and excluded.
- **Vantage point**: one cloud VM, one run, 2026-12-23T13:04:11+00:00 to 2026-12-23T13:21:18+00:00 UTC. Geo-blocking/bot-walls against that vantage point appear as failures/unknowns, not as zeros.
- **Reproduce**: `cd study && python3 run_study.py --fresh` (uses the repo `src/` if present, else an installed `ai-visibility-audit==0.4.0`). `--analyze-only` rebuilds `study/dataset.csv` and a draft `STUDY.generated.md` from `study/results.jsonl` with no network — it never overwrites the published STUDY.md, which carries post-run corrections a regeneration would lose. `python3 study/verify.py` recomputes every headline from `study/dataset.csv` independently.

## Limitations — read before quoting

- **Curated, not representative.** Well-known sites are likelier than a typical small business to have schema/llms.txt/deliberate robots rules, so population rates are probably worse. Sector mix differs by region, confounding regional gaps.
- **Homepage only** for score/schema/content. Inner pages may carry rich schema the homepage lacks.
- **robots.txt is a request, not a wall.** Blocking in robots.txt does not prove a bot cannot fetch; not blocking does not prove the CDN serves it (live bot-UA test deliberately not run).
- **Survivor bias**: score/schema/Arabic tables cover only homepages that loaded for this client from this vantage point; robots/llms tables cover only determinable states. Denominators are printed everywhere for this reason.
- **One run, one day**: A/B tests, geo redirects, transient outages move individual rows. Aggregates are the finding; single-site rows are a snapshot.
- **Score is the tool's rubric** (crawler access 25, llms.txt 15, structured data 20, legibility 15, freshness 10, entity facts 10, meta/i18n 5). Raw per-check results are in `study/results.jsonl` for re-weighting.

## How to quote this study

- Quote it like this: 'We attempted to audit 200 curated well-known sites (60 Egypt-focused, 60 UAE-focused, 80 global). Of the 104 whose robots.txt we could read, 29.8% (31/104) fully block at least one AI crawler; 80.0% (92/115) of determinable sites have no llms.txt. Egypt-focused sites: 24/26 determinable had no llms.txt.' Always carry the denominator.
- Do NOT quote: the superseded single-attempt pilot from earlier the same day; 'top 200 sites' (curated, not ranked); 'X% of Egyptian/UAE websites' (regional robots denominators are only 22/24); an Arabic-vs-English gap (Arabic-content n=16); single-site scores as whole-site verdicts; any geographic conclusion from the regional table (sector mix unmatched — descriptive counts only); llms.txt absence as a defect (adoption-rate framing only).

