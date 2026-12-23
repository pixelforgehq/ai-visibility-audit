# ai-visibility-audit

**Is your website visible to AI answer engines — or invisible to them?**

When someone asks ChatGPT, Claude, Gemini or Perplexity *"what is the best X in my city?"*, the answer is built from websites those engines can actually **read, understand and trust**. Most websites were only ever optimised for Google blue links. This tool audits the other half: the machine-readability layer that decides whether an AI answer names you or your competitor.

Zero dependencies. Pure Python standard library. Reports in **English and Arabic** — built for the bilingual (EN/AR) web that most AEO tools ignore. In Arabic, every check message, score band and section heading is translated; check ids (`robots.exists`), technical tokens (`robots.txt`, `llms.txt`, `JSON-LD`, bot names, HTTP codes) and JSON keys stay in English.

> 🇪🇬🇦🇪 **العربية؟** اقرأ [README.ar.md](README.ar.md) — تقرير عربي كامل: عناوين الأقسام ورسائل الفحوصات وأسماء التصنيفات كلها بالعربية، وتبقى معرّفات الفحص والرموز التقنية ومفاتيح JSON بالإنجليزية: `ai-visibility-audit https://example.com --lang ar`

## Install

```bash
git clone https://github.com/Moayadelganzory2657/ai-visibility-audit
cd ai-visibility-audit && pip install -e .
```

## Usage

```bash
ai-visibility-audit https://example.com
ai-visibility-audit example.com --lang ar --format md -o report.md
ai-visibility-audit https://example.com --format json
ai-visibility-audit https://example.com --fail-under 70   # CI gate

# Whole-site mode: audit every page in the sitemap, weakest first
ai-visibility-audit https://example.com --site --max-pages 30

# Competitor comparison: you vs. a rival, head to head
ai-visibility-audit https://your-site.com --compare https://rival.com
```

In `--site` mode the site-level checks (crawler access, llms.txt) run once, every sitemap page is scored on the page-level checks (60 points), and the site score is *site points (max 40) + average page score (max 60)*. A page listed in your sitemap that returns 404 scores 0 and is flagged — dead sitemap URLs actively mislead crawlers.

## What it checks (100 points)

| Category | Points | What it verifies |
|---|---|---|
| Crawler access | 25 | `robots.txt` doesn't block 18 known AI/search bots (GPTBot, ClaudeBot, PerplexityBot, Google-Extended…), **and** the homepage is *actually served* when fetched with real AI-bot user-agents — a 200 for humans means nothing if your CDN serves bots a Cloudflare challenge |
| llms.txt | 15 | `/llms.txt` exists, is real text (not an SPA fallback), and is useful: title, sections, ≥5 links to key pages |
| Structured data | 20 | JSON-LD present; Organization/LocalBusiness entity schema with address/phone/sameAs; WebSite, WebPage, FAQPage coverage |
| Content legibility | 15 | Enough words readable in **raw HTML** (not JS-only), sane H1/H2 structure, and question-style headings — Q&A-shaped content is what AI answers quote |
| Freshness | 10 | A truthful `dateModified` / `<time>` / Last-Modified signal. Future-dated "freshness" is flagged, never rewarded |
| Entity fact density | 10 | Phone, email, address, sameAs profiles, opening hours — fact-dense pages get cited; vague marketing copy gets ignored |
| Meta & language | 5 | Title, description, canonical, OpenGraph, `lang` — and for Arabic-majority pages, `dir="rtl"` |

Score bands: **90+ AI-native · 75+ Fully legible · 55+ AI-competitive · 35+ Partially visible · <35 AI-invisible**

## Why this exists

This tool was distilled from a real remediation campaign: auditing a bilingual EN/AR scaffolding-rental site in Sharjah, UAE, taking it from **69 → 91/100**, then running five rounds of citation testing (78 AI answers across ChatGPT, Gemini, Perplexity and Claude). The pattern that emerged is exactly what this tool measures:

- **Web-grounded answers** cite sites that pass these checks.
- **Maps/review-grounded answers** are a different game (reviews, directories) — this tool is honest about that boundary and only scores what a website itself controls.

## What it does *not* do

- It does not query ChatGPT/Claude/etc. for citation tests (that needs accounts and is rate-limited; a citation-matrix workflow is on the roadmap).
- It never invents data: every point is traceable to bytes your server actually served during the run.
- It does not reward tricks: faked `dateModified` values are called out, not scored.

## Roadmap

- [x] Multi-page audit (audit a whole sitemap, not one page) — shipped in 0.2.0 as `--site`
- [ ] Citation-matrix helper (structured prompt sets for manual EN/AR citation testing)
- [x] Competitor comparison mode (your score vs. a rival's, side by side) — shipped in 0.3.0 as `--compare`
- [ ] HTML report output

## Contributing

Contributions are welcome — especially new crawler entries in `src/ai_visibility_audit/bots.py` (one line each, with a source link in your PR), new checks, and translations. See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

MIT — see [LICENSE](LICENSE).
