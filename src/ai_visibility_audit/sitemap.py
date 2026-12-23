"""Sitemap discovery and parsing (stdlib XML only).

Supports plain urlsets and sitemap indexes (one level of recursion),
which covers the overwhelming majority of real sites.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from urllib.parse import urlparse

from .fetcher import fetch
from .messages import t

_LOC_RE = re.compile(r"<loc>\s*([^<\s]+)\s*</loc>", re.I)

# Real sitemaps often mix in non-page URLs (image sitemaps, assets, feeds).
# Auditing a .webp as a "page" is nonsense, so these never enter the list.
NON_PAGE_EXTENSIONS = (
    ".xml", ".txt", ".pdf", ".jpg", ".jpeg", ".png", ".gif", ".webp",
    ".svg", ".ico", ".css", ".js", ".json", ".zip", ".gz", ".mp4",
    ".mp3", ".woff", ".woff2", ".ttf", ".eot", ".doc", ".docx",
    ".xls", ".xlsx", ".rss", ".atom",
)


def is_page_url(url: str) -> bool:
    path = urlparse(url).path.lower()
    return not path.endswith(NON_PAGE_EXTENSIONS)


def parse_sitemap_xml(xml_text: str) -> tuple[list[str], list[str]]:
    """Return (page_urls, child_sitemap_urls) from a sitemap document.

    Uses a real XML parser first; falls back to a <loc> regex scan for the
    malformed-but-common sitemaps found in the wild.
    """
    pages: list[str] = []
    children: list[str] = []
    try:
        root = ET.fromstring(xml_text)
        tag = root.tag.lower()
        is_index = tag.endswith("sitemapindex")
        for loc in root.iter():
            if loc.tag.lower().endswith("loc") and loc.text:
                (children if is_index else pages).append(loc.text.strip())
    except ET.ParseError:
        locs = _LOC_RE.findall(xml_text)
        if "<sitemapindex" in xml_text.lower():
            children = locs
        else:
            pages = locs
    return pages, children


def discover_pages(root_url: str, timeout: float = 15.0,
                   max_pages: int = 20, sitemap_url: str | None = None,
                   lang: str = "en") -> tuple[list[str], str | None]:
    """Discover up to `max_pages` same-host page URLs from the sitemap.

    Returns (urls, error). The site's root URL is always first.
    """
    parsed = urlparse(root_url)
    root = f"{parsed.scheme}://{parsed.netloc}"
    host = parsed.netloc.lower()
    candidates = [sitemap_url] if sitemap_url else [root + "/sitemap.xml", root + "/sitemap_index.xml"]

    pages: list[str] = []
    seen: set[str] = set()

    def _add(url: str):
        u = url.strip()
        if not u or u in seen:
            return
        if urlparse(u).netloc.lower() != host:
            return
        if not is_page_url(u):
            return
        seen.add(u)
        pages.append(u)

    _add(root + "/")
    fetched_any = False
    for cand in candidates:
        r = fetch(cand, timeout=timeout)
        if not r.ok or not r.body:
            continue
        fetched_any = True
        found, children = parse_sitemap_xml(r.body)
        for u in found:
            _add(u)
        for child in children[:10]:  # one level of sitemap-index recursion
            cr = fetch(child, timeout=timeout)
            if cr.ok and cr.body:
                cfound, _ = parse_sitemap_xml(cr.body)
                for u in cfound:
                    _add(u)
            if len(pages) >= max_pages + 1:
                break
        if pages:
            break

    if not fetched_any:
        return pages[:max_pages], t(lang, "sitemap.none")
    return pages[:max_pages], None
