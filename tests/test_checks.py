"""Unit tests — no network. Run: python -m pytest"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from datetime import datetime, timedelta, timezone

from ai_visibility_audit.audit import AuditReport, PageAudit, SiteAuditReport, band_for
from ai_visibility_audit.checks import (
    CheckResult,
    bot_blocked,
    check_facts,
    check_freshness,
    check_llms,
    check_meta,
    check_robots,
    check_schema,
    extract_jsonld,
    parse_robots,
    visible_text,
)
from ai_visibility_audit.compare import build_comparison
from ai_visibility_audit.fetcher import FetchResult
from ai_visibility_audit.report import (to_compare_text, to_markdown, to_site_markdown,
                                        to_site_text, to_text)

ROBOTS_OK = """
User-agent: *
Allow: /

User-agent: GPTBot
Allow: /

User-agent: ClaudeBot
Allow: /

User-agent: PerplexityBot
Allow: /

User-agent: OAI-SearchBot
Allow: /
"""

ROBOTS_BLOCKING = """
User-agent: GPTBot
Disallow: /

User-agent: *
Allow: /
"""

# One rule block naming several bots — robots.txt applies the Disallow to all
# of them, not only to the last user-agent line.
ROBOTS_MULTI_UA = """
User-agent: GPTBot
User-agent: ClaudeBot
Disallow: /
"""

# A site-wide block with an exception: partial, not a full block.
ROBOTS_BLOCK_WITH_ALLOW = """
User-agent: GPTBot
Disallow: /
Allow: /en/
"""

# A bot's own group replaces the wildcard group entirely.
ROBOTS_SPECIFIC_OVERRIDES_WILDCARD = """
User-agent: *
Disallow: /

User-agent: GPTBot
Allow: /
"""

HTML_GOOD = """<!doctype html>
<html lang="en">
<head>
<title>Example Scaffolding Rental in Sharjah</title>
<meta name="description" content="A factual description of the service that is long enough to be useful for search and AI answers.">
<link rel="canonical" href="https://example.com/">
<meta property="og:title" content="Example">
<script type="application/ld+json">
{"@context":"https://schema.org","@type":"LocalBusiness","name":"Example",
 "telephone":"+971-6-555-1234","email":"info@example.com",
 "address":{"@type":"PostalAddress","addressLocality":"Sharjah"},
 "sameAs":["https://www.linkedin.com/company/example"],
 "openingHours":"Mo-Sa 08:00-18:00",
 "dateModified":"2026-11-20"}
</script>
<script type="application/ld+json">
{"@context":"https://schema.org","@type":"FAQPage","mainEntity":[]}
</script>
</head>
<body>
<h1>Example Scaffolding Rental</h1>
<h2>What is Cup Lock scaffolding?</h2>
<p>Call us on +971 6 555 1234 on Industrial Area Road, Sharjah.</p>
<h2>How much does rental cost?</h2>
<h2>Why choose a certified supplier?</h2>
""" + ("<p>Factual service description with specifications and coverage areas. </p>" * 120) + """
</body></html>"""

LLMS_GOOD = """# Example Company

> One-line factual summary of what the company does and where.

## Services
- [Cup Lock Rental](https://example.com/en/services/cup-lock)
- [Props](https://example.com/en/services/props)

## Areas
- [Sharjah](https://example.com/en/areas/sharjah)
- [Ajman](https://example.com/en/areas/ajman)
- [Dubai](https://example.com/en/areas/dubai)

## Contact
- [Contact](https://example.com/en/contact)
"""


def test_parse_robots_groups():
    groups = parse_robots(ROBOTS_OK)
    assert "gptbot" in groups
    assert not bot_blocked(groups, "GPTBot")
    assert not bot_blocked(groups, "ClaudeBot")


def test_blocked_bot_detected():
    groups = parse_robots(ROBOTS_BLOCKING)
    assert bot_blocked(groups, "GPTBot")
    assert not bot_blocked(groups, "ClaudeBot")


def test_check_robots_pass_and_fail():
    ok = check_robots(FetchResult(url="x", status=200, body=ROBOTS_OK))
    assert any(r.id == "robots.ai_bots" and r.status == "pass" for r in ok)
    bad = check_robots(FetchResult(url="x", status=200, body=ROBOTS_BLOCKING))
    assert any(r.id == "robots.ai_bots" and r.status == "fail" for r in bad)


def test_multi_user_agent_group_applies_to_every_bot():
    groups = parse_robots(ROBOTS_MULTI_UA)
    assert bot_blocked(groups, "GPTBot")
    assert bot_blocked(groups, "ClaudeBot")
    results = check_robots(FetchResult(url="x", status=200, body=ROBOTS_MULTI_UA))
    blocked = [r for r in results if r.id == "robots.ai_bots"][0]
    assert blocked.status == "fail"
    assert set(blocked.details["blocked"]) >= {"GPTBot", "ClaudeBot"}


def test_allow_overrides_disallow_on_longest_match():
    groups = parse_robots(ROBOTS_BLOCK_WITH_ALLOW)
    assert not bot_blocked(groups, "GPTBot")  # /en/ is allowed: partial, not full
    results = check_robots(FetchResult(url="x", status=200, body=ROBOTS_BLOCK_WITH_ALLOW))
    assert all(r.status != "fail" for r in results if r.id == "robots.ai_bots")


def test_partial_block_warns_and_names_the_exception_path():
    """`Disallow: /` + `Allow: /en/` must not read as open access."""
    results = check_robots(FetchResult(url="x", status=200, body=ROBOTS_BLOCK_WITH_ALLOW))
    check = [r for r in results if r.id == "robots.ai_bots"][0]
    assert check.status == "warn"
    assert check.points == 4
    assert "/en/" in check.message and "GPTBot" in check.message
    assert check.details["partial"] == {"GPTBot": ["/en/"]}
    assert check.details["allowed"] == ["/en/"]


def test_full_block_alone_still_fails():
    results = check_robots(FetchResult(url="x", status=200,
                                       body="User-agent: GPTBot\nDisallow: /\n"))
    check = [r for r in results if r.id == "robots.ai_bots"][0]
    assert check.status == "fail"
    assert check.points == 0
    assert "GPTBot" in check.details["blocked"]


def test_no_blocking_rules_is_not_flagged():
    """A permissive wildcard keeps the existing 'nothing named' warn, not a fail."""
    results = check_robots(FetchResult(url="x", status=200,
                                       body="User-agent: *\nAllow: /\n"))
    check = [r for r in results if r.id == "robots.ai_bots"][0]
    assert check.status == "warn"
    assert check.points == 5
    assert "blocks" not in check.message


def test_blank_line_does_not_end_a_robots_group():
    """Pins the lenient reading: a blank line inside a group keeps the rule."""
    groups = parse_robots("User-agent: GPTBot\n\nDisallow: /\n")
    assert bot_blocked(groups, "GPTBot")


def test_specific_group_overrides_wildcard_block():
    groups = parse_robots(ROBOTS_SPECIFIC_OVERRIDES_WILDCARD)
    assert not bot_blocked(groups, "GPTBot")
    assert bot_blocked(groups, "ClaudeBot")   # falls back to the wildcard group


def test_wildcard_block_is_still_detected():
    groups = parse_robots("User-agent: *\nDisallow: /\n")
    assert bot_blocked(groups, "GPTBot")
    assert bot_blocked(groups, "ClaudeBot")


def test_schema_extraction_and_checks():
    docs = extract_jsonld(HTML_GOOD)
    assert len(docs) == 2
    results = check_schema(HTML_GOOD)
    entity = [r for r in results if r.id == "schema.entity"][0]
    assert entity.status == "pass" and entity.points == 7


def test_freshness_recent_and_future():
    docs = extract_jsonld(HTML_GOOD)
    recent = check_freshness(HTML_GOOD, docs, {})
    assert recent.status == "pass"
    future = check_freshness("", [{"dateModified": "2999-01-01"}], {})
    assert future.status == "warn"  # future dates are called out, never rewarded


def test_facts_density():
    docs = extract_jsonld(HTML_GOOD)
    r = check_facts(HTML_GOOD, docs)
    assert r.status == "pass"
    assert "phone" in r.details["found"] and "address" in r.details["found"]


def test_llms_quality():
    good = check_llms(FetchResult(url="x", status=200, body=LLMS_GOOD), None)
    q = [r for r in good if r.id == "llms.quality"][0]
    assert q.status == "pass"
    missing = check_llms(FetchResult(url="x", status=404, body=""), None)
    assert missing[0].status == "fail"


def test_meta_and_text():
    r = check_meta(HTML_GOOD)
    assert r.status == "pass"
    assert "Example Scaffolding Rental" in visible_text(HTML_GOOD)


def test_schema_type_as_list_does_not_crash():
    # Real sites (e.g. manarat-alrowad.com) emit "@type": ["Organization", ...]
    html = ('<script type="application/ld+json">'
            '{"@type":["LocalBusiness","Organization"],"name":"X",'
            '"telephone":"+971-6-555-1234"}</script>')
    results = check_schema(html)
    entity = [r for r in results if r.id == "schema.entity"][0]
    assert entity.status == "pass"


def test_noscript_content_counts_as_visible():
    # Crawlers that don't run JS read <noscript>; prerendered summaries live there.
    html = "<html><body><noscript><p>Prerendered factual summary for crawlers.</p></noscript></body></html>"
    assert "Prerendered factual summary" in visible_text(html)


def test_dir_rtl_detected_for_arabic_pages():
    html = ('<html lang="ar" dir="rtl"><head><title>عنوان عربي طويل بما يكفي للفحص</title>'
            '<meta name="description" content="' + "وصف عربي " * 12 + '"></head>'
            "<body>" + "<p>نص عربي عن تأجير السقالات في الشارقة والإمارات </p>" * 30 + "</body></html>")
    r = check_meta(html)
    assert not any("dir=rtl" in f and "WARNING" in f for f in r.details["found"])


def test_bands():
    assert band_for(95) == "AI-native"
    assert band_for(80) == "Fully legible"
    assert band_for(10) == "AI-invisible"


# --------------------------------------------------------------- pluralisation

def test_freshness_says_one_day_ago():
    now = datetime.now(timezone.utc)
    one = check_freshness("", [{"dateModified": (now - timedelta(days=1, hours=1)).isoformat()}], {})
    two = check_freshness("", [{"dateModified": (now - timedelta(days=2, hours=1)).isoformat()}], {})
    assert "1 day ago" in one.message
    assert "days ago" not in one.message
    assert "2 days ago" in two.message


def test_site_report_pluralises_the_page_count():
    one = to_site_text(_site_report(1))
    two = to_site_text(_site_report(2))
    assert "1 page audited" in one
    assert "1 pages" not in one
    assert "2 pages audited" in two


# ------------------------------------------------------------ report rendering

def _sample_report(url="https://example.com", score=42.5):
    results = [
        CheckResult("robots.exists", "crawler_access", "pass", 6, 6, "robots.txt present"),
        CheckResult("llms.exists", "llms_txt", "fail", 0, 8, "/llms.txt missing"),
        CheckResult("content.words", "legibility", "warn", 4, 7, "Only 300 words in raw HTML"),
    ]
    return AuditReport(url, score, "Partially visible", results,
                       {"crawler_access": 6, "llms_txt": 0, "legibility": 4})


def _site_report(n_pages):
    site_results = [CheckResult("robots.exists", "crawler_access", "pass", 6, 6, "robots.txt present")]
    pages = [PageAudit(f"https://example.com/p{i}", 40.0,
                       [CheckResult("content.words", "legibility", "fail", 0, 7, "thin page")])
             for i in range(n_pages)]
    return SiteAuditReport("https://example.com", 70.0, "AI-competitive", site_results,
                           {"crawler_access": 6}, pages)


def test_text_report_has_no_markdown_markers():
    out = to_text(_sample_report())
    assert "##" not in out
    assert "**" not in out
    for line in out.splitlines():
        assert not line.startswith("#"), line
    # the headings survive as plain lines
    assert "Category scores" in out.splitlines()
    assert "Checks" in out.splitlines()
    assert "Fix first" in out.splitlines()


def test_text_and_markdown_show_the_same_checks():
    report = _sample_report()
    text, md = to_text(report), to_markdown(report)
    for r in report.results:
        assert r.id in text and r.id in md
        assert f"({r.points}/{r.max_points})" in text
        assert f"({r.points}/{r.max_points})" in md
    text_order = [ln.split("] ", 1)[1].split(" ")[0] for ln in text.splitlines() if ln.startswith("- [")]
    md_order = [ln.split("] ", 1)[1].split(" ")[0].strip("*") for ln in md.splitlines() if ln.startswith("- [")]
    assert text_order == md_order == [r.id for r in report.results]
    assert md.startswith("# ")  # the Markdown renderer still emits Markdown


def test_site_text_report_has_no_markdown_markers():
    out = to_site_text(_site_report(2))
    assert "##" not in out
    assert "**" not in out
    assert "|" not in out          # no Markdown table pipes
    for line in out.splitlines():
        assert not line.startswith("#"), line
    assert to_site_markdown(_site_report(2)).startswith("# ")


def test_compare_text_report_has_no_markdown_markers():
    comp = build_comparison(_sample_report(), [_sample_report("https://rival.example", 30.0)])
    out = to_compare_text(comp)
    assert "##" not in out
    assert "**" not in out
    assert "|" not in out
    for line in out.splitlines():
        assert not line.startswith("#"), line
