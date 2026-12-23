---
name: ai-visibility-audit
description: Audit how visible a website is to AI answer engines (ChatGPT, Claude, Gemini, Perplexity) — AEO/GEO score out of 100 covering robots.txt AI-bot rules, live bot access, llms.txt, JSON-LD, raw-HTML legibility, freshness, and entity facts, with English/Arabic reports, competitor comparison, and draft fix files. Use when asked to check AI-search visibility, AEO/GEO readiness, why a site is not cited by AI answers, to compare a site against competitors, or to generate llms.txt/robots/schema fixes.
license: MIT
compatibility: Requires Python 3.10+ (uvx/pipx/pip) or the bundled MCP server. Network access to the audited site.
metadata:
  author: Moayad Elganzory
  version: "0.4.0"
  homepage: https://github.com/pixelforgehq/ai-visibility-audit
---

# AI Visibility Audit

Scores the machine-readability layer AI answer engines depend on — what
the site itself controls. It does **not** query ChatGPT/Claude/etc., and a
high score does not guarantee citations; say so when reporting results.

## Run it

Zero-dependency Python. Prefer `uvx` (no install), else `pipx`/`pip`:

```bash
uvx ai-visibility-audit https://example.com                 # single page
uvx ai-visibility-audit example.com --lang ar --format md   # Arabic report
uvx ai-visibility-audit https://example.com --format json   # machine-readable
uvx ai-visibility-audit https://example.com --site --max-pages 30
uvx ai-visibility-audit https://your-site.com --compare https://rival.com
uvx ai-visibility-audit https://example.com --fix           # draft fix files
pip install ai-visibility-audit   # or: git clone + pip install -e .
```

If PyPI install fails (package not yet published in your environment),
fall back to running from a clone: `git clone
https://github.com/pixelforgehq/ai-visibility-audit && cd
ai-visibility-audit && pip install -e .`

Exit codes: `0` ok, `1` below `--fail-under`, `2` site could not be fetched.
A fetch failure is **not** a score of 0 — report it as unreachable and
retry once before concluding anything; CDNs sometimes block datacenter IPs.

## MCP server

For MCP clients, register the stdio server (tools: `audit_url`,
`compare_urls`, `generate_fixes`):

```json
{
  "mcpServers": {
    "ai-visibility-audit": {
      "command": "uvx",
      "args": ["--from", "ai-visibility-audit", "ai-visibility-audit-mcp"]
    }
  }
}
```

Equivalent: `uvx ai-visibility-audit mcp`. All tools are read-only; they
fetch the target site and return JSON. `generate_fixes` returns draft
file contents — it writes nothing.

## Interpreting the score

| Band | Score | Meaning |
|---|---|---|
| AI-native | 90+ | Engines can read, understand, and trust the site |
| Fully legible | 75+ | Minor gaps only |
| AI-competitive | 55+ | Visible, but rivals with better structure win citations |
| Partially visible | 35+ | Major machine-readability gaps |
| AI-invisible | <35 | Engines likely cannot read or trust the site |

Categories (100 pts): crawler access 25 (robots.txt rules for 18 AI bots
+ live fetch as GPTBot/ClaudeBot/PerplexityBot/Googlebot), llms.txt 15,
structured data 20, content legibility 15, freshness 10, entity facts 10,
meta/language 5. Always report the score **with** the top failing checks
— the number alone is not actionable. In `--compare` mode, the checks a
rival beats the site on are the action list; if any site failed to fetch,
the verdict is withheld — do not declare a winner.

## Fixing

`--fix [DIR]` drafts `llms.txt`, `robots-ai-snippet.txt`,
`schema-suggestions.jsonld`, and `FIXES.md` from facts the site itself
served. Rules:

- Every `TODO` placeholder must be replaced with a **true** fact or the
  field deleted. Never invent addresses, phone numbers, prices, opening
  hours, reviews, or dates — and never set a future/faked `dateModified`
  (the auditor flags it and AI engines distrust it).
- Merge the robots snippet into the existing `robots.txt`; check for an
  existing `Disallow: /` group for an AI bot and remove it — appending
  `Allow` groups does not override it. Never replace `robots.txt`
  wholesale without diffing.
- Diff against an existing live `/llms.txt` before replacing it; serve it
  as plain text, not an HTML SPA fallback.
- Validate JSON-LD (Rich Results Test / schema.org validator) before
  shipping, then re-run the audit to verify the score actually moved.
- Content fixes are human work: question-shaped H2/H3 headings with
  direct factual answers, real entity facts on the page, `dir="rtl"` on
  Arabic-majority pages.

## Guardrails

- Only audit sites the user owns or explicitly asked about; the tool
  makes a handful of normal HTTP requests per page (plus 4 bot-UA
  fetches unless `--no-live-bots`).
- Do not present the score as a citation guarantee, a ranking, or a
  substitute for checking actual AI answers, Google reviews, or
  directory listings — those are outside what the site controls.
- Reports are available in English and Arabic (`--lang ar`); match the
  user's language.
