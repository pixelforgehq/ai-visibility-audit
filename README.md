<!-- mcp-name: io.github.pixelforgehq/ai-visibility-audit -->
# ai-visibility-audit

**Is your website visible to AI answer engines — or invisible to them?**

[![CI](https://github.com/pixelforgehq/ai-visibility-audit/actions/workflows/ci.yml/badge.svg)](https://github.com/pixelforgehq/ai-visibility-audit/actions/workflows/ci.yml)
[![Python ≥ 3.10](https://img.shields.io/badge/python-%E2%89%A53.10-blue)](pyproject.toml)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

When someone asks ChatGPT, Claude, Gemini or Perplexity *"what is the best X in my city?"*, the answer is built from websites those engines can actually **read, understand and trust**. Most websites were only ever optimised for Google blue links. This tool audits the other half: the machine-readability layer that decides whether an AI answer names you or your competitor.

**Zero dependencies. Pure Python standard library. Reports in English and Arabic** — built for the bilingual (EN/AR) web that most AEO/GEO tools ignore.

> 🇪🇬🇦🇪 **العربية؟** اقرأ [README.ar.md](README.ar.md) — الفحص والتقارير متاحة بالعربية بالكامل: `ai-visibility-audit https://example.com --lang ar`
>
> 🌐 **No-install demo:** open the [live demo](https://pixelforgehq.github.io/ai-visibility-audit/) (source: [`demo/index.html`](demo/index.html)) — enter a URL, get a browser pre-check of its `robots.txt`/`llms.txt` where CORS allows, the exact CLI command for the full audit, and real sample reports rendered. No signup, no backend, no tracking. See [`demo/README.md`](demo/README.md) for its honest limits.

![ai-visibility-audit — Is your website visible to AI answer engines? 100-point score, English/Arabic RTL reports, MIT, zero dependencies](assets/social-preview.png)

## Quickstart (60 seconds)

```bash
git clone https://github.com/pixelforgehq/ai-visibility-audit
cd ai-visibility-audit && pip install -e .

ai-visibility-audit https://example.com
ai-visibility-audit https://example.com --lang ar
```

That's it. Python ≥ 3.10, nothing else to install — the standard library is the whole dependency tree.

> **PyPI status:** published — `pip install ai-visibility-audit`, or run the MCP server with `uvx ai-visibility-audit mcp`. Clone-install above also works. Once it lands, the same audit will run as `pip install ai-visibility-audit` or `uvx ai-visibility-audit https://example.com` — until then those commands won't resolve, and this README won't pretend otherwise.

![Terminal demo: ai-visibility-audit scoring example.com 28.5/100 (AI-invisible) with category scores and a fix-first list](assets/demo.svg)

*Sample output for `example.com`, from [`examples/example-com-report.md`](examples/example-com-report.md). (Maintainers: `assets/demo.svg` is a generated terminal-style asset — swap in a recorded GIF/asciinema cast here if you prefer motion.)*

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

Every point is traceable to bytes your server actually served during the run. If a check can't see evidence, it says so — a failed fetch is reported as a failed fetch, never dressed up as a score.

## Usage cookbook

```bash
# Single page (https:// is added if you omit it)
ai-visibility-audit https://example.com
ai-visibility-audit example.com --lang ar --format md -o report.md
ai-visibility-audit https://example.com --format json

# Whole-site mode: audit every page in the sitemap, weakest first
ai-visibility-audit https://example.com --site --max-pages 30

# Competitor comparison: you vs. a rival, head to head (repeatable)
ai-visibility-audit https://your-site.com --compare https://rival.com

# CI gate: exit 1 if the score drops below your floor
ai-visibility-audit https://example.com --fail-under 70

# Skip the live AI-bot user-agent fetch test
ai-visibility-audit https://example.com --no-live-bots
```

In `--site` mode the site-level checks (crawler access, llms.txt) run once, every sitemap page is scored on the page-level checks (60 points), and the site score is *site points (max 40) + average page score (max 60)*. A page listed in your sitemap that returns 404 scores 0 and is flagged — dead sitemap URLs actively mislead crawlers.

In `--compare` mode you get a score table, per-category deltas, and the exact checks a rival beats you on — which is your action list. If either site can't be fetched, the report withholds the verdict instead of presenting a fake win.

## Real example reports

Snapshots in [`examples/`](examples/) — regenerate any of them with `--format md`:

| Report | Score | What it shows |
|---|---|---|
| [`example-com-report.md`](examples/example-com-report.md) | **28.5/100 — AI-invisible** | A bare page: no llms.txt, no schema, 27 words in raw HTML |
| [`manarat-alrowad-report.md`](examples/manarat-alrowad-report.md) | **82.0/100 — Fully legible** | A bilingual EN/AR business homepage with explicit AI-bot rules and a rich llms.txt — held back by JS-rendered content (0/15 legibility) |
| [`manarat-sharjah-page-report.md`](examples/manarat-sharjah-page-report.md) | **98.5/100 — AI-native** | The same business's server-rendered area page: 1,230 words in raw HTML, full schema coverage, question-style headings |

That homepage-vs-page gap on one real site is the whole point of the tool: identical business, identical facts — the page a crawler can actually read scores **16.5 points higher**. AI engines cite what they can read.

## Arabic / RTL is a first-class citizen, not a translation afterthought

Most AEO/GEO tooling ignores the Arabic web entirely. This tool was distilled from auditing a bilingual EN/AR site in Sharjah, UAE, so:

- **Full Arabic reports** (`--lang ar`) — every label, verdict and fix-first item, not a summary. See [README.ar.md](README.ar.md).
- The audit itself checks `lang` and **`dir="rtl"`** on Arabic-majority pages — a missing `dir` is a real legibility bug for Arabic content, and now it's a scored one.
- The [web demo](https://pixelforgehq.github.io/ai-visibility-audit/) is bilingual too, with an RTL toggle (Arabic browsers start in Arabic).

## Use it from your agent / CI

Three integrations are landing alongside this README — each file in the repo root is the source of truth for its exact invocation once merged:

- **MCP server** — a Model Context Protocol wrapper that exposes the audit as a tool, so MCP-capable assistants (Claude and friends) can audit a URL mid-conversation and reason over the structured JSON report instead of guessing.
- **`SKILL.md`** — an agent skill describing when to reach for this tool and how to run it, for skill-aware coding agents. Drop it in and your agent knows to check AI visibility before/after shipping site changes.
- **GitHub Action (`action.yml`)** — run the audit in CI on every deploy and gate on a score floor, the same idea as `--fail-under` locally. Illustrative shape (see `action.yml` for the real inputs):

  ```yaml
  - uses: pixelforgehq/ai-visibility-audit@main
    with:
      url: https://example.com
      fail-under: "70"
  ```

## What it does *not* do

- It does not query ChatGPT/Claude/etc. for citation tests (that needs accounts and is rate-limited; a citation-matrix workflow is on the roadmap).
- **Maps/review-grounded answers are a different game** (reviews, directories). This tool is honest about that boundary and only scores what a website itself controls, instead of selling one magic number for both.
- It never invents data, and it does not reward tricks: faked `dateModified` values are called out, not scored.

## Roadmap

- [x] Multi-page audit (audit a whole sitemap, not one page) — shipped in 0.2.0 as `--site`
- [x] Competitor comparison mode (your score vs. a rival's, side by side) — shipped in 0.3.0 as `--compare`
- [x] Free static web demo with sample reports — [live demo](https://pixelforgehq.github.io/ai-visibility-audit/) ([`demo/`](demo/))
- [x] PyPI release (`pip install ai-visibility-audit` / `uvx ai-visibility-audit mcp`)
- [ ] Citation-matrix helper (structured prompt sets for manual EN/AR citation testing)
- [ ] HTML report output

## Contributing

Contributions are welcome — especially new crawler entries in `src/ai_visibility_audit/bots.py` (one line each, with a source link in your PR), new checks (pure functions over fetched content, with tests), and translations. Ground rules: zero dependencies, no invented data, no dark patterns. See [CONTRIBUTING.md](CONTRIBUTING.md).

## For maintainers: launch checklist

- **Suggested GitHub topics** (repo Settings → Topics; not settable from code): `aeo`, `geo`, `llms-txt`, `ai-search`, `answer-engine-optimization`, `generative-engine-optimization`, `seo`, `chatgpt`, `claude`, `perplexity`, `arabic`, `rtl`, `mcp`, `github-action`, `python`, `zero-dependencies`
- **Social preview:** upload [`assets/social-preview.png`](assets/social-preview.png) (1280×640) under Settings → General → Social preview.
- **Demo hosting:** publish [`demo/`](demo/) on GitHub Pages or any static host, then link it from the repo description.
- **Before announcing MCP / SKILL / Action:** confirm the merged filenames and inputs, and replace the illustrative Action snippet above with the real one.

## License

MIT — see [LICENSE](LICENSE).
