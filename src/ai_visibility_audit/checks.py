"""All audit checks. Every check is a pure function over fetched content,
so the whole suite is unit-testable without network access.

Each check returns a CheckResult with a status:
  pass = full points, warn = partial points, fail = zero points.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from urllib.parse import urljoin, urlparse

from .bots import AI_BOTS, CHALLENGE_MARKERS, LIVE_TEST_BOTS
from .fetcher import FetchResult, fetch
from .messages import age_phrase, fragment, fragments, join, t


@dataclass
class CheckResult:
    id: str
    category: str
    status: str  # pass | warn | fail
    points: float
    max_points: float
    message: str
    details: dict = field(default_factory=dict)


def _res(cid, cat, status, pts, max_pts, msg, **details):
    return CheckResult(cid, cat, status, round(float(pts), 1), float(max_pts), msg, details)


# ---------------------------------------------------------------- robots.txt

def parse_robots(text: str) -> dict[str, dict[str, list[str]]]:
    """Return {agent_lower: {'allow': [...], 'disallow': [...]}}.

    Consecutive `User-agent` lines share one rule block, so

        User-agent: GPTBot
        User-agent: ClaudeBot
        Disallow: /

    blocks both bots. Resetting the group on every user-agent line silently
    unblocks every bot but the last one in the block.

    Blank lines do not end a group: RFC 9309's grammar allows empty lines
    inside a group, and staying lenient errs toward detecting blocks, which is
    the safer direction for an audit.
    """
    groups: dict[str, dict[str, list[str]]] = {}
    current: list[str] = []
    previous_was_user_agent = False
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue
        key, _, value = line.partition(":")
        key, value = key.strip().lower(), value.strip()
        if key == "user-agent":
            agent = value.lower()
            if not previous_was_user_agent:
                current = []
            if agent:
                if agent not in current:
                    current.append(agent)
                groups.setdefault(agent, {"allow": [], "disallow": []})
            previous_was_user_agent = True
        else:
            previous_was_user_agent = False
            if key in ("allow", "disallow"):
                for agent in current:
                    groups[agent][key].append(value)
    return groups


def _rule_match_length(pattern: str, path: str) -> int:
    """Length of `path` that a robots.txt rule pattern matches (0 = no match).

    Plain patterns are prefix matches; `*` is a wildcard and `$` anchors the
    end of the path, as real robots.txt files use.
    """
    if not pattern:
        return 0
    anchored = pattern.endswith("$")
    body = pattern[:-1] if anchored else pattern
    if "*" in body:
        parts = body.split("*")
        regex = "".join(re.escape(part) + ".*" for part in parts[:-1]) + re.escape(parts[-1])
        match = re.match(regex, path)
        if not match or (anchored and match.end() != len(path)):
            return 0
        return match.end() or 1
    if not path.startswith(body):
        return 0
    if anchored and len(path) != len(body):
        return 0
    return len(body)


def bot_access(groups: dict, bot: str) -> tuple[str, list[str]]:
    """Classify robots.txt access for `bot`: ("blocked" | "partial" | "open", exceptions).

    A bot's own group replaces the `*` group entirely, and between Allow and
    Disallow the longest matching rule wins. So `Disallow: /` with an
    `Allow: /en/` exception leaves most of the site closed: that is a partial
    block, not a full one and not open access. The second element lists the
    Allow paths that keep it from being a full block.
    """
    rules = groups.get(bot.lower())
    if rules is None:
        rules = groups.get("*")
    if rules is None:
        return "open", []
    disallow_best = max((_rule_match_length(p, "/") for p in rules["disallow"]), default=0)
    allow_best = max((_rule_match_length(p, "/") for p in rules["allow"]), default=0)
    if disallow_best == 0 or disallow_best <= allow_best:
        return "open", []
    exceptions = [p for p in rules["allow"] if p.strip() not in ("", "/")]
    return ("partial", exceptions) if exceptions else ("blocked", [])


def bot_blocked(groups: dict, bot: str) -> bool:
    """True if robots.txt fully blocks `bot` from the site root.

    Partial blocks are not full blocks; see `bot_access` for those.
    """
    return bot_access(groups, bot)[0] == "blocked"


def check_robots(robots: FetchResult | None, lang: str = "en") -> list[CheckResult]:
    out = []
    if robots is None or robots.status is None:
        out.append(_res("robots.exists", "crawler_access", "fail", 0, 6,
                        t(lang, "robots.exists.fail")))
        return out
    if not robots.ok:
        out.append(_res("robots.exists", "crawler_access", "warn", 3, 6,
                        t(lang, "robots.exists.warn", status=robots.status)))
        groups = {}
    else:
        out.append(_res("robots.exists", "crawler_access", "pass", 6, 6,
                        t(lang, "robots.exists.pass")))
        groups = parse_robots(robots.body)

    blocked, partial = [], {}
    for name in AI_BOTS:
        access, exceptions = bot_access(groups, name)
        if access == "blocked":
            blocked.append(name)
        elif access == "partial":
            partial[name] = exceptions
    explicit = [b for b in AI_BOTS if b.lower() in groups]
    if blocked:
        out.append(_res("robots.ai_bots", "crawler_access", "fail", 0, 10,
                        t(lang, "robots.ai_bots.fail", bots=", ".join(blocked)),
                        blocked=blocked, partial=partial))
    elif partial:
        # A partial block closes most of the site to those crawlers, which is
        # worse than leaving the site fully open (the 5-point "nothing named"
        # warn below) and far short of a full block (0). 4/10 keeps that order.
        paths = sorted({p for exceptions in partial.values() for p in exceptions})
        out.append(_res("robots.ai_bots", "crawler_access", "warn", 4, 10,
                        t(lang, "robots.ai_bots.warn_partial",
                          paths=", ".join(paths), bots=", ".join(partial)),
                        partial=partial, allowed=paths, explicit=explicit))
    elif len(explicit) >= 4:
        out.append(_res("robots.ai_bots", "crawler_access", "pass", 10, 10,
                        t(lang, "robots.ai_bots.pass_many",
                          count=len(explicit), bots=", ".join(explicit[:6])),
                        explicit=explicit))
    elif explicit:
        out.append(_res("robots.ai_bots", "crawler_access", "pass", 8, 10,
                        t(lang, "robots.ai_bots.pass_some", count=len(explicit)),
                        explicit=explicit))
    else:
        out.append(_res("robots.ai_bots", "crawler_access", "warn", 5, 10,
                        t(lang, "robots.ai_bots.warn_none"),
                        explicit=[]))
    return out


def check_bot_access(base_url: str, timeout: float, lang: str = "en") -> CheckResult:
    """Live-fetch the homepage as real AI bots; a 200 a human gets means
    nothing if the CDN serves bots a challenge page instead."""
    results, blocked = {}, []
    for name, ua in LIVE_TEST_BOTS.items():
        r = fetch(base_url, user_agent=ua, timeout=timeout)
        challenged = any(m in r.body.lower() for m in CHALLENGE_MARKERS)
        served = bool(r.ok and not challenged and len(r.body) > 200)
        results[name] = {"status": r.status, "served": served, "challenge": challenged}
        if not served:
            blocked.append(name)
    if not blocked:
        return _res("bots.live_access", "crawler_access", "pass", 9, 9,
                    t(lang, "bots.live_access.pass"),
                    bots=results)
    if len(blocked) == len(LIVE_TEST_BOTS):
        return _res("bots.live_access", "crawler_access", "fail", 0, 9,
                    t(lang, "bots.live_access.fail"),
                    bots=results)
    return _res("bots.live_access", "crawler_access", "warn", 4, 9,
                t(lang, "bots.live_access.warn", bots=", ".join(blocked)),
                bots=results)


# ------------------------------------------------------------------ llms.txt

def check_llms(llms: FetchResult | None, llms_full: FetchResult | None,
               lang: str = "en") -> list[CheckResult]:
    out = []
    if llms is None or not llms.ok:
        status = llms.status if llms else None
        out.append(_res("llms.exists", "llms_txt", "fail", 0, 8,
                        t(lang, "llms.exists.fail", status=status)))
        return out
    body = llms.body.strip()
    if "<html" in body[:500].lower():
        out.append(_res("llms.exists", "llms_txt", "fail", 0, 8,
                        t(lang, "llms.exists.fail_html")))
        return out
    out.append(_res("llms.exists", "llms_txt", "pass", 8, 8, t(lang, "llms.exists.pass")))

    links = re.findall(r"\[[^\]]+\]\((https?://[^)]+)\)", body)
    has_title = bool(re.search(r"^#\s+\S", body, re.M))
    sections = len(re.findall(r"^##\s+\S", body, re.M))
    words = len(body.split())
    score, notes = 0, []
    if has_title:
        score += 2
    else:
        notes.append(fragment(lang, ("no_h1", None)))
    if len(links) >= 5:
        score += 3
    elif links:
        score += 1
        notes.append(fragment(lang, ("few_links", len(links))))
    else:
        notes.append(fragment(lang, ("no_links", None)))
    if sections >= 2:
        score += 2
    elif sections == 1:
        score += 1
        notes.append(fragment(lang, ("one_section", None)))
    status = "pass" if score >= 6 else "warn"
    msg = t(lang, "llms.quality", words=words, links=len(links), sections=sections)
    if notes:
        msg += t(lang, "llms.quality_missing", notes=join(lang, notes, "semicolon"))
    out.append(_res("llms.quality", "llms_txt", status, score, 7, msg,
                    links=len(links), sections=sections, words=words))
    if llms_full is not None and llms_full.ok and "<html" not in llms_full.body[:500].lower():
        out.append(_res("llms.full", "llms_txt", "pass", 0, 0,
                        t(lang, "llms.full")))
    return out


# -------------------------------------------------------------- structured data

def extract_jsonld(html: str) -> list[dict]:
    blocks = re.findall(
        r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
        html, re.S | re.I)
    docs = []
    for b in blocks:
        try:
            data = json.loads(b.strip())
        except Exception:
            continue
        if isinstance(data, dict) and "@graph" in data:
            docs.extend(x for x in data["@graph"] if isinstance(x, dict))
        elif isinstance(data, dict):
            docs.append(data)
        elif isinstance(data, list):
            docs.extend(x for x in data if isinstance(x, dict))
    return docs


def schema_types(docs: list[dict]) -> set[str]:
    types = set()
    for d in docs:
        t = d.get("@type")
        if isinstance(t, str):
            types.add(t)
        elif isinstance(t, list):
            types.update(x for x in t if isinstance(x, str))
    return types


def check_schema(html: str, lang: str = "en") -> list[CheckResult]:
    out = []
    docs = extract_jsonld(html)
    types = schema_types(docs)
    if not docs:
        out.append(_res("schema.present", "structured_data", "fail", 0, 8,
                        t(lang, "schema.present.fail")))
        return out
    out.append(_res("schema.present", "structured_data", "pass", 8, 8,
                    t(lang, "schema.present.pass", count=len(docs), types=", ".join(sorted(types))),
                    types=sorted(types)))

    entity = {"Organization", "LocalBusiness", "Corporation", "Store", "ProfessionalService"} & types
    if entity:
        def _doc_types(d):
            t = d.get("@type")
            return {t} if isinstance(t, str) else set(t) if isinstance(t, list) else set()
        rich = any((d.get("sameAs") or d.get("address") or d.get("telephone"))
                   for d in docs if entity & _doc_types(d))
        pts = 7 if rich else 4
        out.append(_res("schema.entity", "structured_data", "pass" if rich else "warn", pts, 7,
                        t(lang, "schema.entity.pass" if rich else "schema.entity.warn",
                          types=", ".join(sorted(entity))),
                        types=sorted(entity)))
    else:
        out.append(_res("schema.entity", "structured_data", "fail", 0, 7,
                        t(lang, "schema.entity.fail")))

    extras = []
    pts = 0
    if "WebSite" in types:
        pts += 2; extras.append("WebSite")
    if "WebPage" in types or "Article" in types:
        pts += 1.5; extras.append("WebPage/Article")
    if "FAQPage" in types:
        pts += 1.5; extras.append("FAQPage")
    out.append(_res("schema.coverage", "structured_data", "pass" if pts >= 4 else "warn", pts, 5,
                    t(lang, "schema.coverage.some", extras=", ".join(extras)) if extras
                    else t(lang, "schema.coverage.none"),
                    found=extras))
    return out


# ------------------------------------------------------------------ freshness

def _parse_date(value: str):
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except Exception:
        for fmt in ("%Y-%m-%d", "%a, %d %b %Y %H:%M:%S %Z", "%Y/%m/%d"):
            try:
                return datetime.strptime(value.strip(), fmt)
            except Exception:
                continue
    return None


def check_freshness(html: str, docs: list[dict], headers: dict,
                    lang: str = "en") -> CheckResult:
    candidates = []
    for d in docs:
        for k in ("dateModified", "datePublished"):
            if d.get(k):
                candidates.append(str(d[k]))
    candidates += re.findall(r'property=["\']article:modified_time["\'][^>]+content=["\']([^"\']+)', html, re.I)
    candidates += re.findall(r'<time[^>]+datetime=["\']([^"\']+)', html, re.I)
    if headers.get("last-modified"):
        candidates.append(headers["last-modified"])
    dates = [d for d in (_parse_date(c) for c in candidates) if d]
    if not dates:
        return _res("freshness.signal", "freshness", "fail", 0, 10,
                    t(lang, "freshness.fail"))
    latest = max(dates, key=lambda d: d.replace(tzinfo=d.tzinfo or timezone.utc))
    now = datetime.now(timezone.utc)
    aware = latest if latest.tzinfo else latest.replace(tzinfo=timezone.utc)
    age_days = (now - aware).days
    if age_days < 0:
        return _res("freshness.signal", "freshness", "warn", 4, 10,
                    t(lang, "freshness.future", date=aware.date()),
                    latest=str(aware.date()), age_days=age_days)
    if age_days <= 180:
        return _res("freshness.signal", "freshness", "pass", 10, 10,
                    t(lang, "freshness.pass", date=aware.date(),
                      age=age_phrase(lang, age_days)),
                    latest=str(aware.date()), age_days=age_days)
    if age_days <= 540:
        return _res("freshness.signal", "freshness", "warn", 6, 10,
                    t(lang, "freshness.old", date=aware.date(),
                      age=age_phrase(lang, age_days)),
                    latest=str(aware.date()), age_days=age_days)
    return _res("freshness.signal", "freshness", "warn", 3, 10,
                t(lang, "freshness.very_old", date=aware.date(),
                  age=age_phrase(lang, age_days)),
                latest=str(aware.date()), age_days=age_days)


# ------------------------------------------------------------- content legibility

# NOTE: <noscript> is deliberately NOT stripped. Non-JS crawlers (most AI bots)
# read noscript content, and some sites legitimately prerender their page
# summary inside it. Scripts and styles, however, are never visible text.
_TAG_RE = re.compile(r"<(script|style)[^>]*>.*?</\1>", re.S | re.I)
_ANY_TAG = re.compile(r"<[^>]+>")


def visible_text(html: str) -> str:
    body = _TAG_RE.sub(" ", html)
    body = _ANY_TAG.sub(" ", body)
    return re.sub(r"\s+", " ", body).strip()


def check_content(html: str, base_url: str, lang: str = "en") -> list[CheckResult]:
    out = []
    text = visible_text(html)
    words = len(text.split())
    arabic_chars = len(re.findall(r"[\u0600-\u06FF]", text))
    if words >= 800:
        out.append(_res("content.words", "legibility", "pass", 7, 7,
                        t(lang, "content.words.pass", words=words),
                        words=words))
    elif words >= 300:
        out.append(_res("content.words", "legibility", "warn", 4, 7,
                        t(lang, "content.words.warn", words=words),
                        words=words))
    else:
        out.append(_res("content.words", "legibility", "fail", 0, 7,
                        t(lang, "content.words.fail", words=words),
                        words=words))

    h1 = len(re.findall(r"<h1[\s>]", html, re.I))
    h2 = len(re.findall(r"<h2[\s>]", html, re.I))
    headings = re.findall(r"<h[23][^>]*>(.*?)</h[23]>", html, re.S | re.I)
    q_headings = [h for h in headings if "?" in h or "؟" in h or
                  re.match(r"\s*(how|what|why|when|which|هل|كيف|ما|لماذا|متى|أين)", visible_text(h), re.I)]
    pts = 0
    if h1 == 1:
        pts += 2
    if h2 >= 3:
        pts += 2
    elif h2 >= 1:
        pts += 1
    if q_headings:
        pts += 4 if len(q_headings) >= 3 else 2
    status = "pass" if pts >= 6 else "warn" if pts >= 3 else "fail"
    out.append(_res("content.structure", "legibility", status, pts, 8,
                    t(lang, "content.structure", h1=h1, h2=h2, questions=len(q_headings)),
                    h1=h1, h2=h2, question_headings=len(q_headings),
                    arabic_chars=arabic_chars))
    return out


# ---------------------------------------------------------------- entity facts

def check_facts(html: str, docs: list[dict], lang: str = "en") -> CheckResult:
    text = visible_text(html)
    found = []
    pts = 0.0
    if re.search(r"\+\d[\d\s\-()]{7,}\d", text) or any(d.get("telephone") for d in docs):
        found.append("phone"); pts += 2.5
    if re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", text) or any(d.get("email") for d in docs):
        found.append("email"); pts += 1.5
    if any(d.get("address") for d in docs) or re.search(r"\b(P\.?O\.? Box|Street|Road|Industrial Area|شارع|منطقة صناعية)\b", text, re.I):
        found.append("address"); pts += 2.5
    if any(d.get("sameAs") for d in docs):
        found.append("sameAs profiles"); pts += 2
    if any(d.get("openingHours") or d.get("openingHoursSpecification") for d in docs):
        found.append("opening hours"); pts += 1.5
    status = "pass" if pts >= 7 else "warn" if pts >= 3 else "fail"
    return _res("facts.density", "entity_facts", status, pts, 10,
                t(lang, "facts.density.some", found=fragments(lang, found)) if found
                else t(lang, "facts.density.none"),
                found=found)


# ------------------------------------------------------------------ meta / i18n

def check_meta(html: str, lang: str = "en") -> CheckResult:
    found, pts = [], 0.0
    title = re.search(r"<title[^>]*>(.*?)</title>", html, re.S | re.I)
    if title and 10 <= len(title.group(1).strip()) <= 70:
        found.append("title"); pts += 1.5
    elif title:
        found.append("title (length off)"); pts += 0.75
    if re.search(r'name=["\']description["\'][^>]+content=["\'][^"\']{40,}', html, re.I):
        found.append("meta description"); pts += 1.5
    if re.search(r'rel=["\']canonical["\']', html, re.I):
        found.append("canonical"); pts += 0.75
    if re.search(r'property=["\']og:title["\']', html, re.I):
        found.append("OpenGraph"); pts += 0.75
    lang_m = re.search(r'<html[^>]+lang=["\']([^"\']+)', html, re.I)
    if lang_m:
        found.append(f"lang={lang_m.group(1)}"); pts += 0.5
        text = visible_text(html)
        arabic = len(re.findall(r"[\u0600-\u06FF]", text))
        latin = len(re.findall(r"[A-Za-z]", text))
        if arabic > latin and not re.search(r'dir\s*=\s*["\']rtl["\']', html[:2000], re.I):
            pts -= 0.5
            found.append("WARNING: Arabic-majority page without dir=rtl")
    status = "pass" if pts >= 4 else "warn" if pts >= 2 else "fail"
    return _res("meta.basics", "meta_i18n", status, max(pts, 0), 5,
                t(lang, "meta.basics.some", found=fragments(lang, found)) if found
                else t(lang, "meta.basics.none"),
                found=found)
