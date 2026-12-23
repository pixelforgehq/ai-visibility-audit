"""Localisation: Arabic output is really Arabic, English output does not move.

The English block below is a stored expectation. It is the exact text report
produced before messages were moved into a catalogue, so any accidental change
to an English string fails here.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from ai_visibility_audit import checks  # noqa: E402
from ai_visibility_audit.audit import AuditReport, band_for, run_page_checks  # noqa: E402
from ai_visibility_audit.fetcher import FetchResult  # noqa: E402
from ai_visibility_audit.report import to_markdown, to_text  # noqa: E402

PAGE = ('<html lang="en"><head><title>Scaffolding Rental In Sharjah</title>'
        '<meta name="description" content="A factual description of the scaffolding rental service '
        'in Sharjah, long enough to be useful for search and for AI answers."></head>'
        '<body><h1>Scaffolding rental in Sharjah</h1><h2>What is cup lock scaffolding?</h2>'
        '<p>Call us on +971 6 555 1234, Industrial Area, Sharjah.</p>'
        + '<p>Factual service description with specifications and coverage areas.</p>' * 40
        + '</body></html>')
ROBOTS = "User-agent: *\nAllow: /\n"

EXPECTED_EN_TEXT = """AI Visibility Audit: https://example.com

Score: 28.5/100 — Band: AI-invisible

Category scores

- Crawler access (robots.txt + live bot fetch): 11.0/25
- llms.txt: 0.0/15
- Structured data (JSON-LD): 0.0/20
- Content legibility in raw HTML: 9.0/15
- Freshness signals: 0.0/10
- Entity fact density: 5.0/10
- Meta & language basics: 3.5/5

Checks

- [PASS] robots.exists (6.0/6.0) — robots.txt present
- [WARN] robots.ai_bots (5.0/10.0) — No AI crawler is blocked, but none is named either — access relies on the wildcard rule alone
- [FAIL] llms.exists (0.0/8.0) — /llms.txt missing or not served (HTTP 404) — this file is the map AI engines read first
- [FAIL] schema.present (0.0/8.0) — No JSON-LD structured data found — AI engines get no machine-readable facts about the business
- [FAIL] freshness.signal (0.0/10.0) — No freshness signal anywhere (no dateModified in schema, no <time>, no Last-Modified) — AI engines discount content they cannot date
- [WARN] content.words (4.0/7.0) — Only 343 words in raw HTML — thin pages give AI engines little to quote
- [WARN] content.structure (5.0/8.0) — Structure: 1×H1, 1×H2, 1 question-style headings (Q&A-shaped content is what AI answers quote)
- [WARN] facts.density (5.0/10.0) — Entity facts on page: phone, address — fact-dense pages are what AI engines cite; vague marketing copy is ignored
- [WARN] meta.basics (3.5/5.0) — Meta & language: title, meta description, lang=en

Fix first

1. llms.exists — /llms.txt missing or not served (HTTP 404) — this file is the map AI engines read first
2. schema.present — No JSON-LD structured data found — AI engines get no machine-readable facts about the business
3. freshness.signal — No freshness signal anywhere (no dateModified in schema, no <time>, no Last-Modified) — AI engines discount content they cannot date
4. robots.ai_bots — No AI crawler is blocked, but none is named either — access relies on the wildcard rule alone
5. content.words — Only 343 words in raw HTML — thin pages give AI engines little to quote
6. content.structure — Structure: 1×H1, 1×H2, 1 question-style headings (Q&A-shaped content is what AI answers quote)
7. facts.density — Entity facts on page: phone, address — fact-dense pages are what AI engines cite; vague marketing copy is ignored
8. meta.basics — Meta & language: title, meta description, lang=en"""


def build(lang):
    """A deterministic report: no dates anywhere, so freshness is stable."""
    results = []
    results += checks.check_robots(FetchResult(url="x", status=200, body=ROBOTS), lang)
    results += checks.check_llms(FetchResult(url="x", status=404, body=""), None, lang)
    results += run_page_checks(PAGE, {}, lang)
    score = round(sum(r.points for r in results), 1)
    categories = {}
    for r in results:
        categories[r.category] = categories.get(r.category, 0) + r.points
    return AuditReport("https://example.com", score, band_for(score, lang), results, categories)


def _has_arabic(text):
    return any("\u0600" <= ch <= "\u06FF" for ch in text)


def test_english_text_output_is_unchanged():
    assert to_text(build("en")).strip() == EXPECTED_EN_TEXT


def test_every_arabic_message_is_translated():
    english, arabic = build("en"), build("ar")
    assert len(english.results) == len(arabic.results)
    for en, ar in zip(english.results, arabic.results):
        assert en.id == ar.id
        assert ar.message != en.message, f"{ar.id} was not translated"
        assert _has_arabic(ar.message), f"{ar.id} has no Arabic: {ar.message!r}"


def test_arabic_renderers_carry_the_translated_messages():
    arabic = build("ar")
    text, md = to_text(arabic, "ar"), to_markdown(arabic, "ar")
    for r in arabic.results:
        assert r.message in text
        assert r.message in md
    # the section headings are Arabic too
    assert "الفحوصات" in text and "الفحوصات" in md
    assert "Checks" not in text


def test_band_names_are_arabic():
    assert build("en").band == "AI-invisible"
    assert build("ar").band == "غير ظاهر للذكاء الاصطناعي"
    for score, key in ((95, "native"), (80, "legible"), (60, "competitive"),
                       (40, "partial"), (10, "invisible")):
        assert band_for(score, "en") == band_for(score)
        assert _has_arabic(band_for(score, "ar"))


def test_same_checks_and_points_in_both_languages():
    english, arabic = build("en"), build("ar")
    assert [r.id for r in arabic.results] == [r.id for r in english.results]
    assert [r.points for r in arabic.results] == [r.points for r in english.results]
    assert [r.status for r in arabic.results] == [r.status for r in english.results]
    assert arabic.score == english.score


def test_technical_tokens_stay_latin_in_arabic():
    """robots.txt, llms.txt, JSON-LD, bot names and HTTP codes are not translated."""
    arabic = build("ar")
    messages = {r.id: r.message for r in arabic.results}
    assert "robots.txt" in messages["robots.exists"]
    assert "/llms.txt" in messages["llms.exists"]
    assert "HTTP 404" in messages["llms.exists"]
    assert "JSON-LD" in messages["schema.present"]
    assert "dateModified" in messages["freshness.signal"]
    assert "HTML" in messages["content.words"]
    assert "lang=en" in messages["meta.basics"]


def test_arabic_site_and_compare_headers_are_arabic():
    from ai_visibility_audit.audit import PageAudit, SiteAuditReport
    from ai_visibility_audit.compare import build_comparison
    from ai_visibility_audit.report import to_compare_text, to_site_text

    site = SiteAuditReport("https://example.com", 70.0, band_for(70, "ar"),
                           [checks.CheckResult("robots.exists", "crawler_access",
                                               "pass", 6, 6, "x")],
                           {"crawler_access": 6},
                           [PageAudit("https://example.com/p", 40.0, [])])
    out = to_site_text(site, "ar")
    assert _has_arabic(out)
    assert "pages audited" not in out
    assert "Site-level checks" not in out

    comp = build_comparison(build("en"), [build("en")])
    comp_text = to_compare_text(comp, "ar")
    assert _has_arabic(comp_text)
    assert "Verdict" not in comp_text
