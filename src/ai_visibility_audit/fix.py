"""``--fix`` generator: draft the files an audit says are missing.

Everything generated here is a *draft for human review*, built only from
facts the site itself served during the run (title, meta description,
sitemap URLs, contact facts already on the page). Anything we do not know
is emitted as an explicit ``TODO`` placeholder — this module never invents
an address, a phone number, a date, or a claim about the business.

Outputs (see :class:`FixBundle`):
  - ``llms.txt``                 draft map for AI engines
  - ``robots-ai-snippet.txt``    explicit AI-crawler Allow groups to merge
  - ``schema-suggestions.jsonld`` Organization/WebSite/WebPage skeletons
  - ``FIXES.md``                 what to do with each file, tied to the audit
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse

from .audit import normalize_url
from .bots import AI_BOTS
from .checks import extract_jsonld, visible_text
from .fetcher import fetch
from .sitemap import discover_pages, is_page_url

TODO = "TODO"


# ---------------------------------------------------------------- page facts

@dataclass
class PageFacts:
    url: str
    title: str = ""
    description: str = ""
    canonical: str = ""
    lang: str = ""
    site_name: str = ""
    headings: list = field(default_factory=list)        # (level, text)
    links: list = field(default_factory=list)           # (absolute_url, text)
    same_as: list = field(default_factory=list)
    telephone: str = ""
    email: str = ""
    address: object = None                              # str | dict | None
    existing_schema_types: list = field(default_factory=list)

    @property
    def name(self) -> str:
        return self.site_name or self.title or urlparse(self.url).netloc

    @property
    def question_headings(self) -> list:
        out = []
        for level, text in self.headings:
            if level in (2, 3) and ("?" in text or "؟" in text):
                out.append(text)
        return out


class _FactsParser(HTMLParser):
    """Tolerant extraction; never raises on real-world HTML."""

    def __init__(self, base_url: str):
        super().__init__(convert_charrefs=True)
        self.base = base_url
        self.facts = PageFacts(url=base_url)
        self._capture: str | None = None   # title | h1 | h2 | h3 | a
        self._buf: list[str] = []
        self._href: str = ""

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        f = self.facts
        if tag == "html" and a.get("lang"):
            f.lang = a["lang"]
        elif tag == "title":
            self._capture, self._buf = "title", []
        elif tag in ("h1", "h2", "h3"):
            self._capture, self._buf = tag, []
        elif tag == "a" and a.get("href"):
            self._capture, self._buf, self._href = "a", [], a["href"]
        elif tag == "meta":
            key = (a.get("name") or a.get("property") or "").lower()
            content = a.get("content", "").strip()
            if key == "description" and content and not f.description:
                f.description = content
            elif key == "og:description" and content and not f.description:
                f.description = content
            elif key == "og:site_name" and content:
                f.site_name = content
            elif key == "og:title" and content and not f.title:
                f.title = content
        elif tag == "link" and "canonical" in a.get("rel", "").lower():
            f.canonical = urljoin(self.base, a.get("href", ""))

    def handle_data(self, data):
        if self._capture:
            self._buf.append(data)

    def handle_endtag(self, tag):
        if self._capture is None:
            return
        text = re.sub(r"\s+", " ", "".join(self._buf)).strip()
        f = self.facts
        if tag == "title" and self._capture == "title":
            if text:
                f.title = text
            self._capture = None
        elif tag in ("h1", "h2", "h3") and self._capture == tag:
            if text:
                f.headings.append((int(tag[1]), text))
            self._capture = None
        elif tag == "a" and self._capture == "a":
            href = urljoin(self.base, self._href)
            if href.startswith(("http://", "https://")):
                f.links.append((href, text))
            self._capture = None


_SOCIAL_HOSTS = (
    "linkedin.com", "facebook.com", "instagram.com", "x.com", "twitter.com",
    "youtube.com", "tiktok.com", "github.com",
)
# TLD must be letters, so a sentence-ending period is never swallowed.
_EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)*\.[A-Za-z]{2,}")
_PHONE_RE = re.compile(r"\+\d[\d\s\-()]{7,}\d")


def extract_page_facts(html: str, url: str) -> PageFacts:
    """Pure: pull only verifiable facts out of one page's HTML."""
    parser = _FactsParser(url)
    try:
        parser.feed(html or "")
    except Exception:
        pass  # keep whatever was captured before the malformed part
    f = parser.facts

    docs = extract_jsonld(html or "")
    types: set[str] = set()
    for d in docs:
        t = d.get("@type")
        if isinstance(t, str):
            types.add(t)
        elif isinstance(t, list):
            types.update(x for x in t if isinstance(x, str))
        if not f.telephone and d.get("telephone"):
            f.telephone = str(d["telephone"])
        if not f.email and d.get("email"):
            f.email = str(d["email"])
        if f.address is None and d.get("address"):
            f.address = d["address"]
        same = d.get("sameAs")
        if isinstance(same, str):
            same = [same]
        if isinstance(same, list):
            for s in same:
                if isinstance(s, str) and s not in f.same_as:
                    f.same_as.append(s)
    f.existing_schema_types = sorted(types)

    for href, _text in f.links:
        host = urlparse(href).netloc.lower()
        if any(host == h or host.endswith("." + h) for h in _SOCIAL_HOSTS):
            if href not in f.same_as:
                f.same_as.append(href)

    text = visible_text(html or "")
    if not f.email:
        m = _EMAIL_RE.search(text)
        if m:
            f.email = m.group(0)
    if not f.telephone:
        m = _PHONE_RE.search(text)
        if m:
            f.telephone = re.sub(r"\s+", " ", m.group(0)).strip()
    return f


def _page_label(url: str) -> str:
    path = urlparse(url).path.strip("/")
    if not path:
        return "Home"
    last = path.rsplit("/", 1)[-1]
    label = re.sub(r"[-_]+", " ", last).strip()
    return label[:1].upper() + label[1:] if label else "Home"


def same_host_pages(facts: PageFacts, extra_urls: list | None = None,
                    limit: int = 20) -> list:
    """Ordered, de-duplicated same-host page URLs (sitemap first)."""
    host = urlparse(facts.url).netloc.lower()
    seen: set[str] = set()
    out: list[str] = []

    def _add(u: str):
        u = u.split("#", 1)[0]
        if not u or u in seen:
            return
        if urlparse(u).netloc.lower() != host or not is_page_url(u):
            return
        seen.add(u)
        out.append(u)

    _add(facts.canonical or facts.url)
    for u in extra_urls or []:
        _add(u)
    for href, _text in facts.links:
        _add(href)
    return out[:limit]


# ------------------------------------------------------------------ builders

def build_llms_txt(facts: PageFacts, page_urls: list) -> str:
    """Draft /llms.txt in the llmstxt.org shape: H1, summary, sections."""
    lines = [f"# {facts.name}", ""]
    if facts.description:
        lines += [f"> {facts.description}", ""]
    else:
        lines += [f"> {TODO}: one factual sentence — what this site/business "
                  "does, where, and for whom. Do not add claims you cannot "
                  "back up.", ""]
    lines += ["## Pages", ""]
    link_text = {href.split("#", 1)[0]: text for href, text in facts.links}
    for u in page_urls:
        label = link_text.get(u) or _page_label(u)
        label = label.replace("[", "(").replace("]", ")")[:80]
        lines.append(f"- [{label}]({u})")
    lines += [
        "",
        "## Optional",
        "",
        f"- {TODO}: link the 3-5 pages an AI answer should quote first "
        "(services, pricing policy, contact, FAQ) and delete this note.",
        "",
    ]
    return "\n".join(lines)


def build_robots_snippet(root: str, sitemap_url: str | None = None) -> str:
    """Explicit Allow groups for every known AI crawler.

    A snippet to *merge* into an existing robots.txt — never a wholesale
    replacement, which could silently drop rules the site relies on.
    """
    sitemap = sitemap_url or urljoin(root, "/sitemap.xml")
    lines = [
        "# --- ai-visibility-audit: AI crawler access -------------------------",
        "# Merge into your existing robots.txt; do not replace it wholesale.",
        "# If an existing group below says 'Disallow: /', that rule wins for",
        "# that bot until you remove it — appending Allow groups is not enough.",
        "# Verify the Sitemap URL actually resolves before publishing.",
        "",
    ]
    for bot, purpose in AI_BOTS.items():
        lines += [f"# {purpose}", f"User-agent: {bot}", "Allow: /", ""]
    lines += [f"Sitemap: {sitemap}", ""]
    return "\n".join(lines)


def build_schema_suggestions(facts: PageFacts) -> str:
    """JSON-LD skeletons. Known facts filled in; unknowns stay TODO."""
    root = f"{urlparse(facts.url).scheme}://{urlparse(facts.url).netloc}"
    org: dict = {
        "@type": "Organization",
        "@id": f"{root}/#organization",
        "name": facts.name,
        "url": root + "/",
    }
    if facts.description:
        org["description"] = facts.description
    org["telephone"] = facts.telephone or f"{TODO}: +<country><number>"
    org["email"] = facts.email or f"{TODO}: contact email"
    org["address"] = facts.address or {
        "@type": "PostalAddress",
        "streetAddress": f"{TODO}",
        "addressLocality": f"{TODO}",
        "addressCountry": f"{TODO}: ISO code, e.g. AE or EG",
    }
    org["sameAs"] = facts.same_as or [f"{TODO}: official profile URLs"]
    if facts.lang:
        org["knowsLanguage"] = [facts.lang]

    graph = [
        org,
        {
            "@type": "WebSite",
            "@id": f"{root}/#website",
            "url": root + "/",
            "name": facts.name,
            "publisher": {"@id": f"{root}/#organization"},
        },
        {
            "@type": "WebPage",
            "@id": (facts.canonical or facts.url) + "#webpage",
            "url": facts.canonical or facts.url,
            "name": facts.title or facts.name,
            "isPartOf": {"@id": f"{root}/#website"},
            "dateModified": f"{TODO}: real last-edit date, YYYY-MM-DD — "
                            "never a future or faked date",
        },
    ]
    questions = facts.question_headings
    if questions:
        graph.append({
            "@type": "FAQPage",
            "mainEntity": [
                {
                    "@type": "Question",
                    "name": q,
                    "acceptedAnswer": {
                        "@type": "Answer",
                        "text": f"{TODO}: the same answer the page gives, "
                                "in 1-3 factual sentences",
                    },
                }
                for q in questions[:10]
            ],
        })
    doc = {"@context": "https://schema.org", "@graph": graph}
    header = (
        "<!-- ai-visibility-audit schema suggestions.\n"
        "     Replace every TODO with a true fact or delete the field;\n"
        "     never publish a placeholder. If the business is a physical\n"
        "     location, change Organization to LocalBusiness (or a subtype)\n"
        "     and add geo/openingHours. Paste the JSON-LD block into <head>. -->\n"
    )
    body = json.dumps(doc, indent=2, ensure_ascii=False)
    return f'{header}<script type="application/ld+json">\n{body}\n</script>\n'


def _failing_checks(report) -> list:
    """(id, status, message) for warn/fail checks, either report shape."""
    out, seen = [], set()
    groups = []
    if report is None:
        return out
    groups.append(getattr(report, "results", []) or [])
    groups.append(getattr(report, "site_results", []) or [])
    for page in getattr(report, "pages", []) or []:
        groups.append(getattr(page, "results", []) or [])
    for results in groups:
        for r in results:
            if r.status in ("warn", "fail") and r.id not in seen:
                seen.add(r.id)
                out.append((r.id, r.status, r.message))
    return out


def build_fixes_markdown(facts: PageFacts, report=None,
                         existing_llms: bool = False) -> str:
    lines = [
        f"# AI-visibility fixes for {facts.url}",
        "",
        "Generated drafts — review every file before publishing. "
        "Placeholders marked `TODO` must be replaced with true facts "
        "or deleted; never publish them as-is.",
        "",
    ]
    if report is not None and getattr(report, "score", None) is not None:
        lines += [f"Audit score at generation time: "
                  f"**{report.score}/100 ({report.band})**", ""]
    failing = _failing_checks(report)
    if failing:
        lines += ["## What the audit flagged", ""]
        for cid, status, msg in failing:
            lines.append(f"- [{status.upper()}] **{cid}** — {msg}")
        lines.append("")
    lines += [
        "## Files in this folder",
        "",
        "1. **`llms.txt`** — publish at the site root (`/llms.txt`), served "
        "as plain text (not an HTML SPA fallback)."
        + (" A live `/llms.txt` already exists: diff before replacing it."
           if existing_llms else ""),
        "2. **`robots-ai-snippet.txt`** — merge into the existing "
        "`/robots.txt`. Check for any existing `Disallow: /` group for an "
        "AI bot and remove it; appending Allow groups alone does not "
        "override it. Confirm the `Sitemap:` URL resolves.",
        "3. **`schema-suggestions.jsonld`** — fill in the TODOs, then paste "
        "the block into the `<head>` of the homepage (WebPage block: every "
        "page, with that page's real `dateModified`). Validate with "
        "Google's Rich Results Test / schema.org validator before shipping.",
        "",
        "## Not generated (needs a human)",
        "",
        "- Question-shaped H2/H3 headings with direct, factual answers "
        "under them — the content AI answers actually quote.",
        "- A truthful `dateModified` updated whenever content really changes.",
        "- Reviews and directory listings: earn them, never fabricate them.",
        "",
        "Re-run `ai-visibility-audit <url>` after publishing to verify.",
        "",
    ]
    return "\n".join(lines)


# -------------------------------------------------------------------- bundle

@dataclass
class FixBundle:
    url: str
    files: dict = field(default_factory=dict)   # filename -> content
    error: str | None = None

    def to_dict(self) -> dict:
        return {"url": self.url, "error": self.error, "files": self.files}


def build_fix_bundle(facts: PageFacts, page_urls: list | None = None,
                     report=None, existing_llms: bool = False) -> FixBundle:
    """Pure assembly from already-extracted facts (unit-testable)."""
    parsed = urlparse(facts.url)
    root = f"{parsed.scheme}://{parsed.netloc}"
    pages = same_host_pages(facts, page_urls)
    return FixBundle(url=facts.url, files={
        "llms.txt": build_llms_txt(facts, pages),
        "robots-ai-snippet.txt": build_robots_snippet(root),
        "schema-suggestions.jsonld": build_schema_suggestions(facts),
        "FIXES.md": build_fixes_markdown(facts, report, existing_llms),
    })


def generate_fixes(url: str, timeout: float = 15.0, report=None,
                   max_pages: int = 20) -> FixBundle:
    """Fetch the homepage (+ sitemap, existing llms.txt) and draft fixes."""
    url = normalize_url(url)
    parsed = urlparse(url)
    root = f"{parsed.scheme}://{parsed.netloc}"
    page_url = root + (parsed.path or "/")

    home = fetch(page_url, timeout=timeout)
    if home.status is None:
        return FixBundle(url=url, error=f"Could not fetch the site: {home.error}")
    facts = extract_page_facts(home.body or "", page_url)
    page_urls, _err = discover_pages(url, timeout=timeout, max_pages=max_pages)
    llms = fetch(urljoin(root, "/llms.txt"), timeout=timeout)
    existing_llms = bool(llms.ok and "<html" not in llms.body[:500].lower())
    return build_fix_bundle(facts, page_urls, report=report,
                            existing_llms=existing_llms)
