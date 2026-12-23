"""Audit orchestration: fetch a site once, run every check, score it.

Two modes:
- Single page (run_audit): site-level checks (robots, llms.txt, live bots)
  plus page-level checks for one URL. Score /100.
- Whole site (run_site_audit): site-level checks once, then page-level
  checks for every URL discovered in the sitemap (up to a cap).
  Score = site points (max 40) + average page points (max 60).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from urllib.parse import urljoin, urlparse

from . import checks
from .fetcher import fetch
from .messages import band_name, t
from .sitemap import discover_pages

CATEGORY_MAX = {
    "crawler_access": 25,
    "llms_txt": 15,
    "structured_data": 20,
    "legibility": 15,
    "freshness": 10,
    "entity_facts": 10,
    "meta_i18n": 5,
}
SITE_CATEGORIES = ("crawler_access", "llms_txt")            # max 40
PAGE_CATEGORIES = ("structured_data", "legibility", "freshness",
                   "entity_facts", "meta_i18n")             # max 60
PAGE_MAX = sum(CATEGORY_MAX[c] for c in PAGE_CATEGORIES)    # 60
SITE_MAX = sum(CATEGORY_MAX[c] for c in SITE_CATEGORIES)    # 40


def band_for(score: float, lang: str = "en") -> str:
    if score >= 90:
        return band_name(lang, "native")
    if score >= 75:
        return band_name(lang, "legible")
    if score >= 55:
        return band_name(lang, "competitive")
    if score >= 35:
        return band_name(lang, "partial")
    return band_name(lang, "invisible")


def _points(results: list) -> float:
    return round(sum(r.points for r in results), 1)


def _cat_scores(results: list) -> dict:
    cat: dict[str, float] = {}
    for r in results:
        cat[r.category] = cat.get(r.category, 0) + r.points
    return {k: round(v, 1) for k, v in cat.items()}


def _result_dict(r) -> dict:
    return {
        "id": r.id, "category": r.category, "status": r.status,
        "points": r.points, "max_points": r.max_points,
        "message": r.message, "details": r.details,
    }


# ------------------------------------------------------------------ dataclasses

@dataclass
class AuditReport:
    url: str
    score: float
    band: str
    results: list = field(default_factory=list)
    category_scores: dict = field(default_factory=dict)
    error: str | None = None

    def to_dict(self) -> dict:
        return {
            "url": self.url, "score": self.score, "band": self.band,
            "category_scores": self.category_scores, "error": self.error,
            "checks": [_result_dict(r) for r in self.results],
        }


@dataclass
class PageAudit:
    url: str
    score: float  # out of PAGE_MAX (60)
    results: list = field(default_factory=list)
    error: str | None = None
    counted: bool = True

    def to_dict(self) -> dict:
        return {
            "url": self.url, "score": self.score, "max_score": PAGE_MAX,
            "counted_in_average": self.counted, "error": self.error,
            "checks": [_result_dict(r) for r in self.results],
        }


@dataclass
class SiteAuditReport:
    url: str
    score: float
    band: str
    site_results: list = field(default_factory=list)
    site_category_scores: dict = field(default_factory=dict)
    pages: list = field(default_factory=list)
    discovery_error: str | None = None
    error: str | None = None

    @property
    def counted_pages(self) -> list:
        return [p for p in self.pages if p.counted]

    def to_dict(self) -> dict:
        return {
            "url": self.url, "score": self.score, "band": self.band,
            "site_category_scores": self.site_category_scores,
            "site_max": SITE_MAX, "page_max": PAGE_MAX,
            "discovery_error": self.discovery_error, "error": self.error,
            "site_checks": [_result_dict(r) for r in self.site_results],
            "pages": [p.to_dict() for p in self.pages],
        }


# ------------------------------------------------------------------ check runners

def run_site_checks(root: str, timeout: float, live_bots: bool, page_url: str,
                    lang: str = "en") -> list:
    """Robots + llms.txt + live bot access. These describe the whole site."""
    robots = fetch(urljoin(root, "/robots.txt"), timeout=timeout)
    llms = fetch(urljoin(root, "/llms.txt"), timeout=timeout)
    llms_full = fetch(urljoin(root, "/llms-full.txt"), timeout=timeout)
    results: list = []
    results += checks.check_robots(robots, lang)
    if live_bots:
        results.append(checks.check_bot_access(page_url, timeout, lang))
    else:
        results.append(checks.CheckResult(
            "bots.live_access", "crawler_access", "warn", 4.5, 9,
            t(lang, "bots.live_access.skipped"), {}))
    results += checks.check_llms(llms, llms_full, lang)
    return results


def run_page_checks(html: str, headers: dict, lang: str = "en") -> list:
    """Everything that varies per page: schema, legibility, freshness, facts, meta."""
    docs = checks.extract_jsonld(html)
    results: list = []
    results += checks.check_schema(html, lang)
    results.append(checks.check_freshness(html, docs, headers, lang))
    results += checks.check_content(html, "", lang)
    results.append(checks.check_facts(html, docs, lang))
    results.append(checks.check_meta(html, lang))
    return results


def audit_page(url: str, timeout: float, lang: str = "en") -> PageAudit:
    r = fetch(url, timeout=timeout)
    if r.status is None:
        return PageAudit(url, 0, error=t(lang, "audit.page_fail", error=r.error), counted=False)
    if r.status in (404, 410):
        dead = checks.CheckResult(
            "page.dead", "legibility", "fail", 0, 0,
            t(lang, "page.dead", status=r.status), {})
        return PageAudit(url, 0, results=[dead],
                         error=f"HTTP {r.status}", counted=True)
    results = run_page_checks(r.body or "", r.headers, lang)
    # A truncated body (intermediary cut the stream) is audited as-is, but the
    # caveat travels with the score so reports never present it as clean truth.
    return PageAudit(url, _points(results), results, error=r.error)


# ------------------------------------------------------------------ entry points

def normalize_url(url: str) -> str:
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    return url


def run_audit(url: str, timeout: float = 15.0, live_bots: bool = True,
              lang: str = "en") -> AuditReport:
    url = normalize_url(url)
    parsed = urlparse(url)
    root = f"{parsed.scheme}://{parsed.netloc}"
    page_url = root + (parsed.path or "/")

    home = fetch(page_url, timeout=timeout)
    if home.status is None:
        return AuditReport(url, 0, band_for(0, lang),
                           error=t(lang, "audit.site_fail", error=home.error))
    results = run_site_checks(root, timeout, live_bots, page_url, lang)
    results += run_page_checks(home.body or "", home.headers, lang)
    score = _points(results)
    return AuditReport(url, score, band_for(score, lang), results, _cat_scores(results))


def aggregate_site_score(site_points: float, page_scores: list[float]) -> float:
    """Site points (max 40) + mean page points (max 60). Pure; unit-tested."""
    if not page_scores:
        return round(site_points, 1)
    return round(site_points + sum(page_scores) / len(page_scores), 1)


def run_site_audit(url: str, timeout: float = 15.0, live_bots: bool = True,
                   max_pages: int = 20, sitemap_url: str | None = None,
                   lang: str = "en") -> SiteAuditReport:
    url = normalize_url(url)
    parsed = urlparse(url)
    root = f"{parsed.scheme}://{parsed.netloc}"
    home_url = root + (parsed.path or "/")

    home = fetch(home_url, timeout=timeout)
    if home.status is None:
        return SiteAuditReport(url, 0, band_for(0, lang),
                               error=t(lang, "audit.site_fail", error=home.error))

    site_results = run_site_checks(root, timeout, live_bots, home_url, lang)
    site_points = _points(site_results)

    page_urls, discovery_error = discover_pages(url, timeout=timeout,
                                                max_pages=max_pages,
                                                sitemap_url=sitemap_url, lang=lang)
    pages: list[PageAudit] = []
    for pu in page_urls:
        if pu.rstrip("/") == home_url.rstrip("/"):
            results = run_page_checks(home.body or "", home.headers, lang)
            pages.append(PageAudit(pu, _points(results), results))
        else:
            pages.append(audit_page(pu, timeout, lang))

    counted = [p.score for p in pages if p.counted]
    score = aggregate_site_score(site_points, counted)
    return SiteAuditReport(url, score, band_for(score, lang), site_results,
                           _cat_scores(site_results), pages, discovery_error)
