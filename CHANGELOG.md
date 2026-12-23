# Changelog

## 0.4.0 — 2026-12-23

**This release changes verdicts on some sites.** Three bugs meant some sites were scored wrong: a valid short `robots.txt` or `llms.txt` was reported as unfetchable, a page without a closing `</html>` lost its freshness signal, and a `robots.txt` group naming several bots blocked only the last one. English report text is unchanged, byte for byte.

- **Short responses are kept**: any 2xx body is accepted whatever its size; only an empty or whitespace-only `200` is still treated as a transport failure. The old 200-byte cutoff cost a site 6 points and produced a false "robots.txt could not be fetched".
- **A missing `</html>` is no longer truncation**: HTML5 does not require the closing tag, and the old heuristic cost five identical requests plus four seconds of backoff on a valid page. Truncation is now detected from real signals only, and the partial-body fallback keeps the response headers, so `Last-Modified` reaches the freshness check instead of being dropped.
- **`robots.txt` groups parse correctly**: consecutive `User-agent` lines share one rule block, a bot's own group replaces `*`, and `Allow` overrides `Disallow` on the longest match (with `*` and `$` support). Before, a group naming several bots applied its rules to the last one only, and `Allow` never overrode anything.
- **New partial-block verdict**: `Disallow: /` with an `Allow` exception is a warn at 4/10 that names the exception paths and the affected bots. It used to be reported as a full block; calling it open access would be the worse error.
- **`--format text` renders plain text** instead of building Markdown and stripping it, which used to print `#Category scores` and a broken `##https://...` page line.
- **Correct plurals**: "1 day ago", "1 page audited", and the Arabic numeral agreement that goes with them.
- **Arabic is complete**: every check message, score band, section heading and "fix first" item is translated. Check ids, technical tokens (`robots.txt`, `llms.txt`, `JSON-LD`, bot names, HTTP codes) and JSON keys stay in English, so `--lang ar` now produces an Arabic report rather than Arabic chrome around English findings.
- **Tests**: 50, including a stored expectation for the English text report, a local HTTP server for the fetcher, and a per-message Arabic translation check.

## 0.3.0 — 2026-12-06

- **Competitor comparison (`--compare URL`, repeatable)**: audits your site and each rival with the same mode (single-page or `--site`) and produces a head-to-head report — score table, per-category deltas, and the exact checks a rival beats you on, which is your action list. Works in text/Markdown/JSON, EN + AR.
- Honesty fix: if any site in a comparison could not be fetched, the report flags its 0 as a failed fetch and withholds the verdict instead of presenting a fake win.

## 0.2.0 — 2026-12-06

- **Whole-site audit (`--site`)**: discovers pages from `sitemap.xml` (urlsets and sitemap indexes, one level of recursion, with a tolerant fallback parser for malformed sitemaps) and audits every page up to `--max-pages` (default 20; `--sitemap` overrides discovery). Site score = site-level points (robots + llms.txt + live bots, max 40) + the average page score (schema, legibility, freshness, facts, meta; max 60).
- Site reports (text/Markdown/JSON, EN + AR) list every page weakest-first and call out the pages to fix first; a sitemap URL that returns 404/410 is scored 0 and flagged — dead URLs in a sitemap actively mislead crawlers.
- Internal refactor: page-level and site-level checks are separate runners, so single-page scores are unchanged from 0.1.0.

## 0.1.0 — 2026-12-06

Initial public release.

- 11 checks across 7 categories, scored out of 100: robots.txt AI-bot rules for 18 crawlers, live bot-access fetch tests (GPTBot, ClaudeBot, PerplexityBot, Googlebot), llms.txt presence and quality, JSON-LD entity/coverage checks, raw-HTML legibility and question-heading detection, freshness signals (with future-date detection), entity fact density, and meta/language basics including the Arabic `dir=rtl` check.
- Reports in English and Arabic, in text, Markdown and JSON formats.
- `--fail-under` exit gate for CI.
- Zero runtime dependencies (Python ≥ 3.10 standard library only).
- Resilient fetcher: retries transient TLS/proxy failures, detects truncated HTML responses (missing `</html>` or short Content-Length) instead of auditing half a page, and counts `<noscript>` prerendered content as crawler-visible text.
