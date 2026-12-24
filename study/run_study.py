#!/usr/bin/env python3
"""Defensible dataset study for ai-visibility-audit (Agent 4/7, 2026-12-23).

Sample: 200 curated well-known public domains (60 Egypt-focused, 60 UAE-focused,
80 global). Curated, NOT random and NOT a traffic-ranked "top sites" list --
headlines must say so.

Per site, at most 4 unique URLs are requested, at most 4 hosts concurrently, one stream per host,: /, /robots.txt, /llms.txt, /llms-full.txt.
The audit tool is imported unmodified from PyPI ai-visibility-audit==0.4.0 (venv)
(single-page mode, live-bot test disabled: no spoofed GPTBot/ClaudeBot
user-agents are sent in this study). One disclosed adaptation: the shipped
fetcher retries transport errors up to 5 attempts; this study bounds that to
3 attempts at 8s (checks/scoring unmodified, same single-attempt primitive),
because 5x4 URLs on a dead host is ~200s of hammering a host that is not
answering. Retries at all are essential here: a single-attempt variant run
earlier the same day (../study/) lost 108/200 homepages, mostly to TLS
handshake timeouts on this network path, which would have badly biased every
denominator. That run is superseded by this one; do not quote it.

A caching wrapper around the tool's fetcher records the exact robots.txt /
llms.txt responses the tool saw, so (a) no duplicate requests are made and
(b) headline robots/llms classifications are computed from the same bytes,
with an RFC 9309-correct parser (most-specific group wins; the tool's
bot_blocked falls through to the '*' group even when a bot-specific group
exists, which can overcount blocking -- both lists are kept in the dataset).

Denominators are explicit per metric and exclude "unknown":
  robots metrics : robots.txt 200 (parsed) or 404/410 (= allow-all)
  llms metrics   : llms.txt 200-text (present), 200-HTML SPA fallback or
                   404/410 (absent); 401/403/5xx/transport = unknown, excluded
  score/schema   : homepage HTTP 2xx only (error/challenge bodies never scored)

Usage:
  python3 run_study.py --selftest      # parser unit checks, no network
  python3 run_study.py --limit 5       # smoke test
  python3 run_study.py                 # collect (resumes) + analyze
  python3 run_study.py --fresh         # discard results, re-collect
  python3 run_study.py --analyze-only  # rebuild outputs from results.jsonl
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
import subprocess
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOL_SRC = HERE.parent / "src"  # repo layout: study/ sits at repo root; falls back to installed package if absent
RESULTS = HERE / "results.jsonl"
FETCH_TIMEOUT = 8.0
MAX_ATTEMPTS = 3  # bounded version of the tool's 5-attempt retry (see docstring)
SITE_CAP_SECONDS = 180
CONCURRENCY = 4  # distinct hosts only; one stream per host

SITES: list[tuple[str, str, str]] = [
    ('egypt.gov.eg', 'EG', 'government'), ('presidency.eg', 'EG', 'government'),
    ('cabinet.gov.eg', 'EG', 'government'), ('cbe.org.eg', 'EG', 'government'),
    ('egx.com.eg', 'EG', 'government'), ('mcit.gov.eg', 'EG', 'government'),
    ('mohp.gov.eg', 'EG', 'government'), ('moe.gov.eg', 'EG', 'government'),
    ('mof.gov.eg', 'EG', 'government'), ('eta.gov.eg', 'EG', 'government'),
    ('egypt.travel', 'EG', 'government'), ('parliament.gov.eg', 'EG', 'government'),
    ('ahram.org.eg', 'EG', 'news/media'), ('youm7.com', 'EG', 'news/media'),
    ('almasryalyoum.com', 'EG', 'news/media'), ('shorouknews.com', 'EG', 'news/media'),
    ('elwatannews.com', 'EG', 'news/media'), ('masrawy.com', 'EG', 'news/media'),
    ('cairo24.com', 'EG', 'news/media'), ('dailynewsegypt.com', 'EG', 'news/media'),
    ('egyptindependent.com', 'EG', 'news/media'), ('filgoal.com', 'EG', 'news/media'),
    ('btolat.com', 'EG', 'news/media'), ('cbc-eg.com', 'EG', 'news/media'),
    ('jumia.com.eg', 'EG', 'commerce/services'), ('amazon.eg', 'EG', 'commerce/services'),
    ('btech.com', 'EG', 'commerce/services'), ('elarabygroup.com', 'EG', 'commerce/services'),
    ('propertyfinder.com.eg', 'EG', 'commerce/services'), ('dubizzle.com.eg', 'EG', 'commerce/services'),
    ('elmenus.com', 'EG', 'commerce/services'), ('vezeeta.com', 'EG', 'commerce/services'),
    ('wuzzuf.net', 'EG', 'commerce/services'), ('fawry.com', 'EG', 'commerce/services'),
    ('paymob.com', 'EG', 'commerce/services'), ('breadfast.com', 'EG', 'commerce/services'),
    ('nbe.com.eg', 'EG', 'finance/telecom'), ('banquemisr.com', 'EG', 'finance/telecom'),
    ('cibeg.com', 'EG', 'finance/telecom'), ('alexbank.com', 'EG', 'finance/telecom'),
    ('hsbc.com.eg', 'EG', 'finance/telecom'), ('vodafone.com.eg', 'EG', 'finance/telecom'),
    ('orange.eg', 'EG', 'finance/telecom'), ('etisalat.eg', 'EG', 'finance/telecom'),
    ('te.eg', 'EG', 'finance/telecom'), ('cu.edu.eg', 'EG', 'education'),
    ('asu.edu.eg', 'EG', 'education'), ('alexu.edu.eg', 'EG', 'education'),
    ('aucegypt.edu', 'EG', 'education'), ('mans.edu.eg', 'EG', 'education'),
    ('tanta.edu.eg', 'EG', 'education'), ('aast.edu', 'EG', 'education'),
    ('egyptair.com', 'EG', 'travel/industry'), ('nileair.com', 'EG', 'travel/industry'),
    ('emaarmisr.com', 'EG', 'travel/industry'), ('sodic.com', 'EG', 'travel/industry'),
    ('orascom.com', 'EG', 'travel/industry'), ('elsewedyelectric.com', 'EG', 'travel/industry'),
    ('efghermes.com', 'EG', 'travel/industry'), ('swvl.com', 'EG', 'travel/industry'),
    ('u.ae', 'UAE', 'government'), ('dubai.ae', 'UAE', 'government'),
    ('visitdubai.com', 'UAE', 'government'), ('visitabudhabi.ae', 'UAE', 'government'),
    ('rta.ae', 'UAE', 'government'), ('dewa.gov.ae', 'UAE', 'government'),
    ('mohap.gov.ae', 'UAE', 'government'), ('moe.gov.ae', 'UAE', 'government'),
    ('mofa.gov.ae', 'UAE', 'government'), ('khda.gov.ae', 'UAE', 'government'),
    ('dha.gov.ae', 'UAE', 'government'), ('wam.ae', 'UAE', 'government'),
    ('khaleejtimes.com', 'UAE', 'news/media'), ('gulfnews.com', 'UAE', 'news/media'),
    ('thenationalnews.com', 'UAE', 'news/media'), ('albayan.ae', 'UAE', 'news/media'),
    ('emaratalyoum.com', 'UAE', 'news/media'), ('skynewsarabia.com', 'UAE', 'news/media'),
    ('timeoutdubai.com', 'UAE', 'news/media'), ('lovindubai.com', 'UAE', 'news/media'),
    ('whatson.ae', 'UAE', 'news/media'), ('noon.com', 'UAE', 'commerce/services'),
    ('amazon.ae', 'UAE', 'commerce/services'), ('talabat.com', 'UAE', 'commerce/services'),
    ('careem.com', 'UAE', 'commerce/services'), ('propertyfinder.ae', 'UAE', 'commerce/services'),
    ('bayut.com', 'UAE', 'commerce/services'), ('dubizzle.com', 'UAE', 'commerce/services'),
    ('mumzworld.com', 'UAE', 'commerce/services'), ('ounass.com', 'UAE', 'commerce/services'),
    ('namshi.com', 'UAE', 'commerce/services'), ('sharafdg.com', 'UAE', 'commerce/services'),
    ('carrefouruae.com', 'UAE', 'commerce/services'), ('emiratesnbd.com', 'UAE', 'finance/telecom'),
    ('adcb.com', 'UAE', 'finance/telecom'), ('mashreq.com', 'UAE', 'finance/telecom'),
    ('dib.ae', 'UAE', 'finance/telecom'), ('adib.ae', 'UAE', 'finance/telecom'),
    ('etisalat.ae', 'UAE', 'finance/telecom'), ('du.ae', 'UAE', 'finance/telecom'),
    ('virginmobile.ae', 'UAE', 'finance/telecom'), ('emirates.com', 'UAE', 'travel/industry'),
    ('etihad.com', 'UAE', 'travel/industry'), ('flydubai.com', 'UAE', 'travel/industry'),
    ('airarabia.com', 'UAE', 'travel/industry'), ('emaar.com', 'UAE', 'travel/industry'),
    ('nakheel.com', 'UAE', 'travel/industry'), ('damacproperties.com', 'UAE', 'travel/industry'),
    ('aldar.com', 'UAE', 'travel/industry'), ('adnoc.ae', 'UAE', 'travel/industry'),
    ('dpworld.com', 'UAE', 'travel/industry'), ('aramex.com', 'UAE', 'travel/industry'),
    ('jumeirah.com', 'UAE', 'travel/industry'), ('zu.ac.ae', 'UAE', 'education'),
    ('uaeu.ac.ae', 'UAE', 'education'), ('aud.edu', 'UAE', 'education'),
    ('aus.edu', 'UAE', 'education'), ('ku.ac.ae', 'UAE', 'education'),
    ('mbzuai.ac.ae', 'UAE', 'education'), ('burjkhalifa.ae', 'UAE', 'travel/industry'),
    ('bbc.com', 'global', 'news/media'), ('cnn.com', 'global', 'news/media'),
    ('nytimes.com', 'global', 'news/media'), ('theguardian.com', 'global', 'news/media'),
    ('washingtonpost.com', 'global', 'news/media'), ('wsj.com', 'global', 'news/media'),
    ('ft.com', 'global', 'news/media'), ('economist.com', 'global', 'news/media'),
    ('reuters.com', 'global', 'news/media'), ('apnews.com', 'global', 'news/media'),
    ('bloomberg.com', 'global', 'news/media'), ('aljazeera.com', 'global', 'news/media'),
    ('google.com', 'global', 'tech'), ('microsoft.com', 'global', 'tech'),
    ('apple.com', 'global', 'tech'), ('openai.com', 'global', 'tech'),
    ('anthropic.com', 'global', 'tech'), ('perplexity.ai', 'global', 'tech'),
    ('github.com', 'global', 'tech'), ('stackoverflow.com', 'global', 'tech'),
    ('wikipedia.org', 'global', 'tech'), ('mozilla.org', 'global', 'tech'),
    ('wordpress.org', 'global', 'tech'), ('shopify.com', 'global', 'tech'),
    ('stripe.com', 'global', 'tech'), ('notion.so', 'global', 'tech'),
    ('slack.com', 'global', 'tech'), ('zoom.us', 'global', 'tech'),
    ('salesforce.com', 'global', 'tech'), ('adobe.com', 'global', 'tech'),
    ('cloudflare.com', 'global', 'tech'), ('vercel.com', 'global', 'tech'),
    ('figma.com', 'global', 'tech'), ('canva.com', 'global', 'tech'),
    ('atlassian.com', 'global', 'tech'), ('hubspot.com', 'global', 'tech'),
    ('amazon.com', 'global', 'commerce/services'), ('ebay.com', 'global', 'commerce/services'),
    ('etsy.com', 'global', 'commerce/services'), ('walmart.com', 'global', 'commerce/services'),
    ('target.com', 'global', 'commerce/services'), ('ikea.com', 'global', 'commerce/services'),
    ('nike.com', 'global', 'commerce/services'), ('adidas.com', 'global', 'commerce/services'),
    ('zara.com', 'global', 'commerce/services'), ('hm.com', 'global', 'commerce/services'),
    ('netflix.com', 'global', 'commerce/services'), ('spotify.com', 'global', 'commerce/services'),
    ('airbnb.com', 'global', 'commerce/services'), ('booking.com', 'global', 'commerce/services'),
    ('uber.com', 'global', 'commerce/services'), ('whitehouse.gov', 'global', 'government'),
    ('gov.uk', 'global', 'government'), ('europa.eu', 'global', 'government'),
    ('un.org', 'global', 'government'), ('who.int', 'global', 'government'),
    ('worldbank.org', 'global', 'government'), ('nasa.gov', 'global', 'government'),
    ('harvard.edu', 'global', 'education'), ('mit.edu', 'global', 'education'),
    ('stanford.edu', 'global', 'education'), ('ox.ac.uk', 'global', 'education'),
    ('coursera.org', 'global', 'education'), ('khanacademy.org', 'global', 'education'),
    ('tesla.com', 'global', 'travel/industry'), ('samsung.com', 'global', 'tech'),
    ('visa.com', 'global', 'finance/telecom'), ('mastercard.com', 'global', 'finance/telecom'),
    ('paypal.com', 'global', 'finance/telecom'), ('hsbc.com', 'global', 'finance/telecom'),
    ('delta.com', 'global', 'travel/industry'), ('lufthansa.com', 'global', 'travel/industry'),
    ('qatarairways.com', 'global', 'travel/industry'), ('marriott.com', 'global', 'travel/industry'),
    ('reddit.com', 'global', 'news/media'), ('linkedin.com', 'global', 'tech'),
    ('pinterest.com', 'global', 'tech'), ('discord.com', 'global', 'tech'),
    ('whatsapp.com', 'global', 'tech'), ('telegram.org', 'global', 'tech'),
]

AI_BOT_NAMES = [
    "GPTBot", "OAI-SearchBot", "ChatGPT-User", "ClaudeBot", "Claude-SearchBot",
    "Claude-User", "PerplexityBot", "Perplexity-User", "Google-Extended",
    "Googlebot", "Bingbot", "Applebot-Extended", "CCBot", "Meta-ExternalAgent",
    "Cohere-ai", "Bytespider", "Amazonbot", "YouBot",
]
HEADLINE_BOTS = ["GPTBot", "ClaudeBot", "PerplexityBot", "Google-Extended",
                 "OAI-SearchBot", "Claude-SearchBot", "CCBot",
                 "Meta-ExternalAgent", "Bytespider", "Googlebot"]


# ---------------------------------------------------------------- robots parse
def parse_robots(text: str) -> dict[str, dict[str, list[str]]]:
    """RFC 9309 groups: consecutive User-agent lines share following rules;
    a User-agent line after rules starts a new group. Comments/blank/other
    fields (Sitemap:, Crawl-delay:) do not end a group header."""
    groups: dict[str, dict[str, list[str]]] = {}
    current: list[str] = []
    seen_rules = False
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue
        key, _, value = line.partition(":")
        key, value = key.strip().lower(), value.strip()
        if key == "user-agent":
            if seen_rules:
                current, seen_rules = [], False
            agent = value.lower()
            if agent not in current:
                current.append(agent)
            groups.setdefault(agent, {"allow": [], "disallow": []})
        elif key in ("allow", "disallow") and current:
            seen_rules = True
            for agent in current:
                groups[agent][key].append(value)
    return groups


def bot_fully_blocked(groups: dict, bot: str) -> bool:
    """Most-specific group wins (RFC 9309): bot group if present, else '*'.
    Fully blocked = Disallow: / with no Allow: / in that group."""
    g = groups.get(bot.lower(), groups.get("*"))
    if not g:
        return False
    return "/" in g["disallow"] and "/" not in g["allow"]


def bot_restricted(groups: dict, bot: str) -> bool:
    g = groups.get(bot.lower())
    return bool(g and any(g["disallow"]))


def selftest() -> None:
    g = parse_robots("User-agent: GPTBot\nUser-agent: ClaudeBot\nDisallow: /\n")
    assert bot_fully_blocked(g, "GPTBot") and bot_fully_blocked(g, "ClaudeBot")
    assert not bot_fully_blocked(g, "PerplexityBot")
    # bot-specific group overrides wildcard block
    g = parse_robots("User-agent: *\nDisallow: /\n\nUser-agent: GPTBot\nAllow: /\nDisallow: /private\n")
    assert not bot_fully_blocked(g, "GPTBot"), "specific group must win"
    assert bot_fully_blocked(g, "ClaudeBot"), "wildcard applies to others"
    assert bot_restricted(g, "GPTBot")
    # empty disallow = allow all
    g = parse_robots("User-agent: *\nDisallow:\n")
    assert not bot_fully_blocked(g, "GPTBot")
    # partial restriction is not a full block
    g = parse_robots("User-agent: GPTBot\nDisallow: /admin\n")
    assert not bot_fully_blocked(g, "GPTBot") and bot_restricted(g, "GPTBot")
    print("selftest OK")


# --------------------------------------------------------------------- worker
def worker(domain: str, region: str, sector: str) -> dict:
    sys.path.insert(0, str(TOOL_SRC))
    import http.client

    import ai_visibility_audit.audit as audit_mod
    from ai_visibility_audit.audit import band_for, run_page_checks, run_site_checks
    from ai_visibility_audit.fetcher import DEFAULT_UA, FetchResult, _fetch_once

    cache: dict[str, object] = {}

    def bounded_fetch(url, user_agent=DEFAULT_UA, timeout=FETCH_TIMEOUT):
        """Tool's _fetch_once with retries bounded to MAX_ATTEMPTS (tool ships 5).
        Mirrors the tool: retry transport errors and tiny-200s, keep best partial."""
        last_error, best_partial = None, b""
        for attempt in range(MAX_ATTEMPTS):
            try:
                result = _fetch_once(url, user_agent, timeout)
                if result.status is not None:
                    if result.ok and len(result.body) < 200:
                        last_error = f"suspiciously small response ({len(result.body)} bytes)"
                    else:
                        return result
                else:
                    last_error = result.error
            except http.client.IncompleteRead as e:
                if e.partial and len(e.partial) > len(best_partial):
                    best_partial = e.partial
                last_error = "IncompleteRead: response truncated by an intermediary"
            except Exception as e:
                last_error = f"{type(e).__name__}: {e}"
            if attempt < MAX_ATTEMPTS - 1:
                time.sleep(0.8)
        if best_partial:
            return FetchResult(url=url, status=200,
                               body=best_partial.decode("utf-8", errors="replace"),
                               error="response truncated; audit ran on a partial body")
        return FetchResult(url=url, status=None, error=last_error)

    def caching_fetch(url, user_agent=None, timeout=FETCH_TIMEOUT):
        if url not in cache:
            # If homepage AND robots both failed at transport level, the host
            # is not answering this client: do not keep knocking for llms.txt.
            # It is recorded unknown (excluded), never absent.
            home_r = cache.get(f"https://{domain}/")
            robots_r = cache.get(f"https://{domain}/robots.txt")
            if ("/llms" in url and home_r is not None and home_r.status is None
                    and robots_r is not None and robots_r.status is None):
                cache[url] = FetchResult(
                    url=url, status=None,
                    error="not attempted: homepage and robots.txt both transport-failed")
            elif user_agent is None:
                cache[url] = bounded_fetch(url, timeout=timeout)
            else:
                cache[url] = bounded_fetch(url, user_agent=user_agent, timeout=timeout)
        return cache[url]

    audit_mod.fetch = caching_fetch

    url = f"https://{domain}"
    row: dict = {
        "domain": domain, "url": url, "region": region, "sector": sector,
        "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "status": "failed", "error": None, "homepage_status": None,
        "score": None, "band": None,
    }

    home = caching_fetch(url + "/")
    row["homepage_status"] = home.status
    row["homepage_error"] = home.error
    row["homepage_bytes"] = len(home.body or "")

    # Site checks always run (robots/llms are determinable even when the
    # homepage itself is bot-walled); page checks/score only on HTTP 2xx.
    results = run_site_checks(url, FETCH_TIMEOUT, False, url + "/")
    if home.status is not None and 200 <= home.status < 300:
        results += run_page_checks(home.body or "", home.headers)
        score = round(sum(r.points for r in results), 1)
        row["score"] = score
        row["band"] = band_for(score)
        cat: dict[str, float] = {}
        for r in results:
            cat[r.category] = round(cat.get(r.category, 0) + r.points, 1)
        row["category_scores"] = cat
        row["status"] = "ok"
    elif home.status is not None:
        row["status"] = "http_error"
        row["error"] = f"homepage returned HTTP {home.status} to the audit UA"
    else:
        row["status"] = "failed"
        row["error"] = f"homepage fetch failed: {home.error}"

    by_id = {r.id: r for r in results}

    # --- robots classification from the exact bytes the tool fetched
    robots = cache.get(url + "/robots.txt")
    row["robots_status"] = robots.status if robots else None
    row["robots_error"] = robots.error if robots else None
    if robots is not None and robots.status is not None and 200 <= robots.status < 300 \
            and "<html" not in (robots.body or "")[:500].lower():
        groups = parse_robots(robots.body or "")
        row["robots_known"] = True
        row["blocked_bots"] = [b for b in AI_BOT_NAMES if bot_fully_blocked(groups, b)]
        row["restricted_bots"] = [b for b in AI_BOT_NAMES if bot_restricted(groups, b)]
        row["explicit_bots"] = [b for b in AI_BOT_NAMES if b.lower() in groups]
    elif robots is not None and robots.status in (404, 410):
        row["robots_known"] = True  # no robots.txt = allow-all per RFC 9309
        row["blocked_bots"] = row["restricted_bots"] = row["explicit_bots"] = []
    else:
        row["robots_known"] = False
        row["blocked_bots"] = row["restricted_bots"] = row["explicit_bots"] = None
    rc = by_id.get("robots.ai_bots")
    row["blocked_bots_tool"] = rc.details.get("blocked") if rc is not None else None

    # --- llms classification, unknown excluded from denominator
    llms = cache.get(url + "/llms.txt")
    row["llms_status"] = llms.status if llms else None
    row["llms_error"] = llms.error if llms else None
    row["llms_bytes"] = len(llms.body or "") if llms else None
    if llms is not None and llms.status is not None and 200 <= llms.status < 300:
        if "<html" in (llms.body or "")[:500].lower():
            row["llms_state"] = "absent_spa_fallback"
        elif len((llms.body or "").strip()) == 0:
            row["llms_state"] = "absent_empty"
        else:
            row["llms_state"] = "present"
    elif llms is not None and llms.status in (404, 410):
        row["llms_state"] = "absent_404"
    else:
        row["llms_state"] = "unknown"
    row["llms_present"] = row["llms_state"] == "present"
    row["llms_known"] = row["llms_state"] != "unknown"
    row["llms_full_present"] = "llms.full" in by_id

    # --- page-level fields (only meaningful when status == ok)
    schema = by_id.get("schema.present")
    row["has_schema"] = bool(schema and schema.status == "pass") if row["status"] == "ok" else None
    row["schema_types"] = schema.details.get("types", []) if schema else []
    row["has_entity_schema"] = (bool(by_id.get("schema.entity")
                                and by_id["schema.entity"].status in ("pass", "warn"))
                                if row["status"] == "ok" else None)
    row["has_faq_schema"] = ("FAQPage" in row["schema_types"]) if row["status"] == "ok" else None
    row["has_website_schema"] = ("WebSite" in row["schema_types"]) if row["status"] == "ok" else None
    words = by_id.get("content.words")
    row["words"] = words.details.get("words") if words else None
    structure = by_id.get("content.structure")
    row["arabic_chars"] = structure.details.get("arabic_chars", 0) if structure else None
    row["arabic_content"] = (row["arabic_chars"] or 0) >= 500 if row["status"] == "ok" else None
    row["question_headings"] = structure.details.get("question_headings") if structure else None
    freshness = by_id.get("freshness.signal")
    row["freshness_status"] = freshness.status if freshness else None
    row["checks"] = [{"id": r.id, "status": r.status, "points": r.points,
                      "max_points": r.max_points, "message": r.message}
                     for r in results]
    return row


# ------------------------------------------------------------------ collector
def collect(limit: int | None, fresh: bool) -> list[dict]:
    if fresh and RESULTS.exists():
        RESULTS.unlink()
    done: dict[str, dict] = {}
    if RESULTS.exists():
        for line in RESULTS.read_text().splitlines():
            if line.strip():
                r = json.loads(line)
                done[r["domain"]] = r
    sites = SITES[:limit] if limit else SITES
    todo = [s for s in sites if s[0] not in done]
    print(f"{len(sites)} sites, {len(done)} already done, {len(todo)} to audit", flush=True)

    def run_one(site):
        domain, region, sector = site
        t0 = time.time()
        try:
            proc = subprocess.run(
                [sys.executable, str(Path(__file__).resolve()), "--worker",
                 domain, region, sector],
                capture_output=True, text=True, timeout=SITE_CAP_SECONDS)
            lines = [l for l in proc.stdout.splitlines() if l.strip()]
            row = json.loads(lines[-1]) if lines else None
            if row is None:
                raise ValueError(f"worker produced no JSON; stderr: {proc.stderr[-300:]}")
        except subprocess.TimeoutExpired:
            row = {"domain": domain, "url": f"https://{domain}", "region": region,
                   "sector": sector, "status": "timeout", "score": None, "band": None,
                   "homepage_status": None, "robots_known": False, "llms_known": False,
                   "llms_state": "unknown",
                   "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                   "error": f"exceeded {SITE_CAP_SECONDS}s hard cap"}
        except Exception as e:
            row = {"domain": domain, "url": f"https://{domain}", "region": region,
                   "sector": sector, "status": "failed", "score": None, "band": None,
                   "homepage_status": None, "robots_known": False, "llms_known": False,
                   "llms_state": "unknown",
                   "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                   "error": f"{type(e).__name__}: {e}"}
        return row, time.time() - t0

    from concurrent.futures import ThreadPoolExecutor, as_completed
    with ThreadPoolExecutor(max_workers=CONCURRENCY) as pool:
        futures = {pool.submit(run_one, s): s for s in todo}
        for i, fut in enumerate(as_completed(futures), 1):
            row, elapsed = fut.result()
            done[row["domain"]] = row
            with RESULTS.open("a") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
            print(f"[{i}/{len(todo)}] {row['domain']:28s} {row['status']:10s} "
                  f"score={row.get('score')} robots_known={row.get('robots_known')} "
                  f"llms={row.get('llms_state')} {elapsed:.1f}s", flush=True)
    return [done[d] for d, _, _ in sites if d in done]


# ------------------------------------------------------------------- analysis
def wilson(n: int, d: int) -> tuple[float, float]:
    if d == 0:
        return (0.0, 0.0)
    z, p = 1.96, n / d
    den = 1 + z * z / d
    centre = (p + z * z / (2 * d)) / den
    half = z * math.sqrt(p * (1 - p) / d + z * z / (4 * d * d)) / den
    return (max(0.0, centre - half), min(1.0, centre + half))


def pct(n: int, d: int, ci: bool = False) -> str:
    if not d:
        return "n/a (0/0)"
    s = f"{100*n/d:.1f}% ({n}/{d})"
    if ci:
        lo, hi = wilson(n, d)
        s += f" [95% CI {100*lo:.0f}–{100*hi:.0f}%]"
    return s


def frac(rows, pred):
    return sum(1 for r in rows if pred(r)), len(rows)


def med_iqr(rows, key="score"):
    vals = sorted(r[key] for r in rows if r.get(key) is not None)
    if not vals:
        return "n/a"
    if len(vals) >= 4:
        q = statistics.quantiles(vals, n=4)
        return f"{statistics.median(vals):.1f} (IQR {q[0]:.1f}–{q[2]:.1f}, n={len(vals)})"
    return f"{statistics.median(vals):.1f} (n={len(vals)})"


def bar(n: int, d: int, width: int = 30) -> str:
    if not d:
        return ""
    filled = round(width * n / d)
    return "█" * filled + "░" * (width - filled)


def analyze(rows: list[dict]) -> dict:
    ok = [r for r in rows if r["status"] == "ok"]
    rk = [r for r in rows if r.get("robots_known")]
    lk = [r for r in rows if r.get("llms_known")]
    regions = ["EG", "UAE", "global"]
    by = {g: [r for r in rows if r["region"] == g] for g in regions}
    ok_by = {g: [r for r in ok if r["region"] == g] for g in regions}
    rk_by = {g: [r for r in rk if r["region"] == g] for g in regions}
    lk_by = {g: [r for r in lk if r["region"] == g] for g in regions}
    dates = sorted(r["checked_at"] for r in rows if r.get("checked_at"))
    run_date = dates[0][:10] if dates else "unknown"

    # dataset.csv (dataset.json deliberately not shipped: one canonical copy)
    fields = ["domain", "url", "region", "sector", "status", "error",
              "homepage_status", "homepage_bytes", "score", "band",
              "robots_status", "robots_known", "blocked_bots", "blocked_bots_tool",
              "restricted_bots", "explicit_bots", "llms_status", "llms_state",
              "llms_known", "llms_present", "llms_bytes", "llms_full_present",
              "has_schema", "schema_types", "has_entity_schema", "has_faq_schema",
              "has_website_schema", "words", "arabic_chars", "arabic_content",
              "question_headings", "freshness_status", "checked_at"]
    with (HERE / "dataset.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            flat = dict(r)
            for k in ("blocked_bots", "blocked_bots_tool", "restricted_bots",
                      "explicit_bots", "schema_types"):
                v = flat.get(k)
                flat[k] = ";".join(v) if isinstance(v, list) else ("" if v is None else v)
            w.writerow(flat)

    def blocked_any(r): return bool(r.get("blocked_bots"))
    def blocks(bot): return lambda r: bot in (r.get("blocked_bots") or [])
    def no_llms(r): return not r.get("llms_present")

    stats = {
        "attempted": len(rows), "ok": len(ok), "robots_known": len(rk),
        "llms_known": len(lk),
        "block_any": frac(rk, blocked_any),
        "block_gptbot": frac(rk, blocks("GPTBot")),
        "no_llms": frac(lk, no_llms),
        "status_counts": dict(Counter(r["status"] for r in rows)),
    }

    L: list[str] = []
    A = L.append
    A("# How visible are Egypt, UAE and global websites to AI answer engines?")
    A("")
    A(f"**Dataset study run {run_date} (UTC) with "
      f"[ai-visibility-audit](https://github.com/pixelforgehq/ai-visibility-audit).** "
      f"{len(rows)} curated, well-known public sites ({len(by['EG'])} Egypt-focused, "
      f"{len(by['UAE'])} UAE-focused, {len(by['global'])} global) were audited once each. "
      f"This is a curated sample, not a random or traffic-ranked one — quote it that way. "
      f"Every number is measured from bytes those servers actually served during the run; "
      f"failures and unknowns are counted and shown, never silently dropped or "
      f"counted as absences.")
    A("")
    A("## Headline numbers (safe to quote, with denominators)")
    A("")
    n, d = frac(rk, blocked_any)
    A(f"- **{pct(n, d, ci=True)} of sites fully block at least one AI crawler** "
      f"in robots.txt (`Disallow: /` for that bot), among sites whose robots.txt "
      f"state could be determined.")
    for bot in HEADLINE_BOTS:
        n, d = frac(rk, blocks(bot))
        A(f"- Block **{bot}**: {pct(n, d, ci=True)}")
    n, d = frac(rk, lambda r: bool(r.get("restricted_bots")))
    A(f"- Name ≥1 AI bot in robots.txt with some restriction: {pct(n, d)}")
    n, d = frac(rk, lambda r: bool(r.get("explicit_bots")))
    A(f"- Name ≥1 AI bot explicitly at all: {pct(n, d)}")
    n, d = frac(lk, no_llms)
    present = sorted(r["domain"] for r in lk if r.get("llms_present"))
    A(f"- **No `/llms.txt`: {pct(n, d, ci=True)}** of sites whose llms.txt state "
      f"could be determined (404/410 or HTML fallback = absent; "
      f"401/403/transport failures excluded as unknown, not counted absent).")
    A(f"  The {len(present)} sites that do serve one: {', '.join(present) if present else 'none'}.")
    for label, key in [("No JSON-LD structured data on the homepage", "has_schema"),
                       ("No FAQPage schema", "has_faq_schema"),
                       ("No Organization/LocalBusiness entity schema", "has_entity_schema")]:
        n, d = frac(ok, lambda r, k=key: not r.get(k))
        A(f"- **{label}: {pct(n, d, ci=True)}** of homepages that loaded (HTTP 2xx).")
    scores = [r["score"] for r in ok]
    if scores:
        bands = Counter(r["band"] for r in ok)
        A(f"- Audit score (homepage, /100): median **{statistics.median(scores):.1f}**, "
          f"mean {statistics.mean(scores):.1f}, min {min(scores):.1f}, max {max(scores):.1f} "
          f"(n={len(scores)} loaded homepages). Bands: " +
          ", ".join(f"{b} {bands.get(b, 0)}" for b in
                    ["AI-native", "Fully legible", "AI-competitive",
                     "Partially visible", "AI-invisible"]) + ".")
    A("")
    A("```text")
    for bot in HEADLINE_BOTS[:6]:
        n, d = frac(rk, blocks(bot))
        A(f"block {bot:<18} {bar(n, d)} {100*n/d:5.1f}%  ({n}/{d})" if d else bot)
    n, d = frac(lk, no_llms)
    if d:
        A(f"{'no llms.txt':<24} {bar(n, d)} {100*n/d:5.1f}%  ({n}/{d})")
    A("```")
    A("")
    A("## Egypt vs UAE vs global")
    A("")
    A("| Metric | Egypt | UAE | Global |")
    A("|---|---|---|---|")

    def region_row(label, pool_by, pred):
        A(f"| {label} | " + " | ".join(pct(*frac(pool_by[g], pred)) for g in regions) + " |")

    region_row("Homepage loaded OK (HTTP 2xx)", by, lambda r: r["status"] == "ok")
    region_row("Fully block ≥1 AI crawler (robots.txt)", rk_by, blocked_any)
    region_row("Block GPTBot", rk_by, blocks("GPTBot"))
    region_row("Block ClaudeBot", rk_by, blocks("ClaudeBot"))
    region_row("Block PerplexityBot", rk_by, blocks("PerplexityBot"))
    region_row("No /llms.txt", lk_by, no_llms)
    region_row("No JSON-LD schema (loaded homepages)", ok_by, lambda r: not r.get("has_schema"))
    region_row("No FAQPage schema (loaded homepages)", ok_by, lambda r: not r.get("has_faq_schema"))
    region_row("No entity schema (loaded homepages)", ok_by, lambda r: not r.get("has_entity_schema"))
    A("| Median score /100 | " + " | ".join(med_iqr(ok_by[g]) for g in regions) + " |")
    A("")
    A("Denominators differ per row by design (see headline definitions). "
      "Regional subsamples are 60/60/80 attempted and smaller after unknowns, "
      "so regional gaps of a few points are within noise — the dataset carries "
      "the raw counts for anyone who wants confidence intervals per cell.")
    A("")

    arabic = [r for r in ok if r.get("arabic_content")]
    other = [r for r in ok if not r.get("arabic_content")]
    A("## Arabic-content homepages vs the rest")
    A("")
    A(f"A homepage counts as Arabic-content when ≥500 Arabic characters are readable "
      f"in its raw HTML (n={len(arabic)} of {len(ok)} loaded homepages; other n={len(other)}). "
      f"This measures the homepage as served to this client (many EG/UAE sites serve "
      f"English by default or render Arabic via JS), not whether the site has an Arabic version.")
    A("")
    A("| Metric | Arabic-content | Other |")
    A("|---|---|---|")
    for label, pred in [("No /llms.txt (llms-known subset)", None),
                        ("No JSON-LD schema", lambda r: not r.get("has_schema")),
                        ("No FAQPage schema", lambda r: not r.get("has_faq_schema"))]:
        if pred is None:
            a = [r for r in arabic if r.get("llms_known")]
            o = [r for r in other if r.get("llms_known")]
            A(f"| {label} | {pct(*frac(a, no_llms))} | {pct(*frac(o, no_llms))} |")
        else:
            A(f"| {label} | {pct(*frac(arabic, pred))} | {pct(*frac(other, pred))} |")
    A(f"| Median score /100 | {med_iqr(arabic)} | {med_iqr(other)} |")
    A("")
    if len(arabic) < 30:
        A(f"**Small Arabic-content n ({len(arabic)}) — suggestive only, do not headline "
          f"an Arabic-vs-English gap from this table alone.**")
        A("")

    A("## Median score by sector (loaded homepages only)")
    A("")
    A("| Sector | Median score | n |")
    A("|---|---|---|")
    sectors: dict[str, list[dict]] = defaultdict(list)
    for r in ok:
        sectors[r["sector"]].append(r)
    for sector in sorted(sectors, key=lambda s: -len(sectors[s])):
        A(f"| {sector} | {med_iqr(sectors[sector])} | {len(sectors[sector])} |")
    A("")

    ranked = sorted(ok, key=lambda r: -r["score"])
    A("## Highest and lowest homepage scores")
    A("")
    A("Homepage only, one fetch sequence, one day — a low score means the homepage "
      "gives AI engines little machine-readable material, not that the whole site is invisible.")
    A("")
    A("| Top 10 | Score | Region | Bottom 10 | Score | Region |")
    A("|---|---|---|---|---|---|")
    for top, bottom in zip(ranked[:10], ranked[-10:][::-1]):
        A(f"| {top['domain']} | {top['score']:.1f} | {top['region']} | "
          f"{bottom['domain']} | {bottom['score']:.1f} | {bottom['region']} |")
    A("")

    status_counts = Counter(r["status"] for r in rows)
    A("## What actually happened during collection")
    A("")
    A(f"- Attempted: {len(rows)}. Outcomes: " +
      ", ".join(f"{k} {v}" for k, v in sorted(status_counts.items())) + ".")
    for g in regions:
        c = Counter(r["status"] for r in by[g])
        A(f"- {g}: " + ", ".join(f"{k} {v}" for k, v in sorted(c.items())) +
          f" (of {len(by[g])}); robots known {len(rk_by[g])}, llms known {len(lk_by[g])}.")
    http_err = Counter(r.get("homepage_status") for r in rows if r["status"] == "http_error")
    if http_err:
        A("- Homepage HTTP errors to the audit UA: " +
          ", ".join(f"HTTP {k} ×{v}" for k, v in sorted(http_err.items(), key=lambda x: str(x[0]))) + ".")
    A(f"- robots.txt determinable for {len(rk)}/{len(rows)}; llms.txt determinable "
      f"for {len(lk)}/{len(rows)} (rest: transport failure or 401/403/5xx — excluded "
      f"from those denominators, listed per-row in dataset.csv).")
    disagree = [r for r in rk if r.get("blocked_bots_tool") is not None
                and set(r["blocked_bots_tool"]) != set(r["blocked_bots"] or [])]
    A(f"- Tool parser vs corrected RFC 9309 parse disagreed on the blocked list for "
      f"{len(disagree)} sites; both lists are in the dataset "
      f"(`blocked_bots` corrected, `blocked_bots_tool` as shipped). Headlines use corrected.")
    shells = [r for r in ok if (r.get("words") or 0) < 100]
    A(f"- {len(shells)}/{len(ok)} loaded homepages had <100 words of raw-HTML text "
      f"(JS shells / interstitials) — scored as served, since that is what a non-JS "
      f"crawler receives.")
    A("")
    A("## Methodology")
    A("")
    A("- **Sample**: curated well-known domains across government, news/media, "
      "commerce/services, finance/telecom, education, travel/industry and tech; "
      "60 Egypt-focused + 60 UAE-focused + 80 global. Region = primary market served, "
      "author-assigned. Full list with labels in `dataset.csv` / `run_study.py`. "
      "Not random, not traffic-ranked: do not call these 'the top 200 sites'.")
    A("- **Tool**: ai-visibility-audit, single-page mode, imported unmodified; "
      "live-bot test disabled (this study sends no spoofed AI-bot user-agents and "
      "adds no extra homepage fetches; the disabled check scores a neutral constant "
      "for every site, so rankings are unaffected but absolute scores differ from a "
      "full audit).")
    A("- **Requests/politeness**: at most 4 hosts concurrently, one stream per host, "
      "≤4 unique URLs per site (homepage, robots.txt, llms.txt, llms-full.txt; "
      "llms files not attempted when homepage and robots both transport-failed — "
      "recorded unknown), honest audit user-agent, redirects followed. Transport "
      "errors are retried up to 3 attempts at 8s timeout (the tool ships 5; bounded "
      "here so dead hosts are not hammered — checks and scoring unmodified). "
      "Retries are necessary on this network path, where a single-attempt pilot the "
      "same day lost most EG/UAE homepages to TLS handshake timeouts (that pilot is "
      "superseded; do not quote it). No crawling, no sitemap mode, no form interaction.")
    A("- **Classifications**: 'fully blocks bot X' = applicable robots group "
      "(X-specific if present, else `*`) has `Disallow: /` without `Allow: /` "
      "(RFC 9309 most-specific-group rule). Partial restrictions recorded separately. "
      "llms.txt present = HTTP 2xx, non-HTML, non-empty; absent = 404/410, HTML "
      "SPA fallback, or empty; anything else = unknown and excluded.")
    A(f"- **Vantage point**: one cloud VM, one run, {dates[0]} to {dates[-1]} UTC. "
      "Geo-blocking/bot-walls against that vantage point appear as failures/unknowns, "
      "not as zeros.")
    A("- **Reproduce**: `python3 run_study.py --fresh` (needs the ai-visibility-audit "
      "repo `src/` or installed ai-visibility-audit==0.4.0). `--analyze-only` rebuilds outputs "
      "from `results.jsonl` with no network. `python3 verify.py` recomputes every "
      "headline from `dataset.csv` independently.")
    A("")
    A("## Limitations — read before quoting")
    A("")
    A("- **Curated, not representative.** Well-known sites are likelier than a typical "
      "small business to have schema/llms.txt/deliberate robots rules, so population "
      "rates are probably worse. Sector mix differs by region, confounding regional gaps.")
    A("- **Homepage only** for score/schema/content. Inner pages may carry rich schema "
      "the homepage lacks.")
    A("- **robots.txt is a request, not a wall.** Blocking in robots.txt does not prove "
      "a bot cannot fetch; not blocking does not prove the CDN serves it (live bot-UA "
      "test deliberately not run).")
    A("- **Survivor bias**: score/schema/Arabic tables cover only homepages that loaded "
      "for this client from this vantage point; robots/llms tables cover only "
      "determinable states. Denominators are printed everywhere for this reason.")
    A("- **One run, one day**: A/B tests, geo redirects, transient outages move "
      "individual rows. Aggregates are the finding; single-site rows are a snapshot.")
    A("- **Score is the tool's rubric** (crawler access 25, llms.txt 15, structured "
      "data 20, legibility 15, freshness 10, entity facts 10, meta/i18n 5). Raw "
      "per-check results are in `study/results.jsonl` for re-weighting.")
    A("")
    A("## Launch copy guardrails")
    A("")
    _ba, _nl, _eg = frac(rk, blocked_any), frac(lk, no_llms), frac(lk_by["EG"], no_llms)
    A(f"- Safe shape: 'We audited {len(rows)} curated well-known sites "
      f"(60 Egypt-focused, 60 UAE-focused, 80 global). Of the {len(rk)} whose "
      f"robots.txt we could read, {pct(*_ba)} fully block at least one AI crawler; "
      f"{pct(*_nl)} of determinable sites have no llms.txt. Egypt-focused sites: "
      f"{_eg[0]}/{_eg[1]} determinable had no llms.txt.' Always carry the denominator.")
    A("- Do NOT quote: the superseded single-attempt pilot from earlier the same day; "
      "'top 200 sites' (curated, not ranked); 'X% of Egyptian/UAE websites' "
      f"(regional robots denominators are only {len(rk_by['EG'])}/{len(rk_by['UAE'])}); "
      f"an Arabic-vs-English gap (Arabic-content n={len(arabic)}); "
      "single-site scores as whole-site verdicts.")
    A("")
    # Never clobber the reviewed STUDY.md at repo root: it carries post-run
    # corrections (denominators, parser-disagreement count) regeneration loses.
    (HERE.parent / "STUDY.generated.md").write_text("\n".join(L) + "\n")

    print(f"\n=== {len(rows)} attempted, {len(ok)} ok, robots-known {len(rk)}, llms-known {len(lk)} ===")
    print("status:", dict(status_counts))
    print("block >=1:", pct(*frac(rk, blocked_any), ci=True))
    for bot in HEADLINE_BOTS[:5]:
        print(f"block {bot}:", pct(*frac(rk, blocks(bot))))
    print("no llms:", pct(*frac(lk, no_llms), ci=True))
    print("no schema:", pct(*frac(ok, lambda r: not r.get("has_schema"))))
    for g in regions:
        print(g, "median", med_iqr(ok_by[g]), "| block>=1", pct(*frac(rk_by[g], blocked_any)),
              "| no llms", pct(*frac(lk_by[g], no_llms)))
    print(f"arabic-content n={len(arabic)} median {med_iqr(arabic)} vs other {med_iqr(other)}")
    return stats


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--fresh", action="store_true")
    ap.add_argument("--analyze-only", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--worker", nargs=3, metavar=("DOMAIN", "REGION", "SECTOR"))
    args = ap.parse_args()

    domains = [d for d, _, _ in SITES]
    assert len(domains) == len(set(domains)) == 200, "sample must be 200 unique domains"

    if args.selftest:
        selftest()
        return 0
    if args.worker:
        print(json.dumps(worker(*args.worker), ensure_ascii=False))
        return 0
    if args.analyze_only:
        rows = [json.loads(l) for l in RESULTS.read_text().splitlines() if l.strip()]
        order = {d: i for i, d in enumerate(domains)}
        rows.sort(key=lambda r: order.get(r["domain"], 9999))
    else:
        rows = collect(args.limit, args.fresh)
    analyze(rows)
    print(f"\nwrote {HERE/'dataset.csv'}, {HERE.parent/'STUDY.generated.md'} (reviewed STUDY.md untouched)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
