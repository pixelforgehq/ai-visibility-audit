"""--fix generator tests — pure functions, no network."""

import json
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from ai_visibility_audit.audit import AuditReport
from ai_visibility_audit.bots import AI_BOTS
from ai_visibility_audit.checks import CheckResult
from ai_visibility_audit.fix import (
    build_fix_bundle,
    build_llms_txt,
    build_robots_snippet,
    build_schema_suggestions,
    extract_page_facts,
    same_host_pages,
)

HTML = """<!doctype html>
<html lang="en">
<head>
<title>Example Scaffolding Rental in Sharjah</title>
<meta name="description" content="Scaffolding rental in Sharjah and Ajman for contractors.">
<meta property="og:site_name" content="Example Scaffolding">
<link rel="canonical" href="https://example.com/">
</head>
<body>
<h1>Example Scaffolding Rental</h1>
<h2>What areas do you cover?</h2>
<p>Call +971 6 555 1234 or email info@example.com.</p>
<h2>How does rental work?</h2>
<a href="/services">Our services</a>
<a href="https://example.com/about">About us</a>
<a href="https://other.example/page">External</a>
<a href="https://www.linkedin.com/company/example">LinkedIn</a>
</body></html>"""

HTML_BARE = "<html><head><title>Bare</title></head><body><h1>Bare</h1></body></html>"


def test_extract_page_facts_uses_only_served_facts():
    f = extract_page_facts(HTML, "https://example.com/")
    assert f.name == "Example Scaffolding"
    assert f.description.startswith("Scaffolding rental")
    assert f.canonical == "https://example.com/"
    assert f.email == "info@example.com"
    assert "555 1234" in f.telephone
    assert "https://www.linkedin.com/company/example" in f.same_as
    assert f.question_headings == ["What areas do you cover?",
                                    "How does rental work?"]


def test_llms_txt_shape_and_links():
    f = extract_page_facts(HTML, "https://example.com/")
    pages = same_host_pages(f, ["https://example.com/services",
                                "https://example.com/contact"])
    text = build_llms_txt(f, pages)
    assert text.startswith("# Example Scaffolding\n")
    assert "> Scaffolding rental" in text
    assert "## Pages" in text
    assert "](https://example.com/services)" in text
    assert "other.example" not in text          # same-host only
    assert "linkedin.com" not in text           # socials are sameAs, not pages


def test_llms_txt_missing_description_is_todo_not_invented():
    f = extract_page_facts(HTML_BARE, "https://bare.example/")
    assert "TODO" in build_llms_txt(f, ["https://bare.example/"])


def test_robots_snippet_names_every_ai_bot():
    text = build_robots_snippet("https://example.com")
    for bot in AI_BOTS:
        assert f"User-agent: {bot}\nAllow: /" in text
    assert "Sitemap: https://example.com/sitemap.xml" in text
    assert "do not replace" in text.lower()


def test_schema_suggestions_valid_jsonld_with_todos():
    f = extract_page_facts(HTML, "https://example.com/")
    text = build_schema_suggestions(f)
    block = re.search(r'<script type="application/ld\+json">\n(.*)\n</script>',
                      text, re.S)
    doc = json.loads(block.group(1))
    types = [node["@type"] for node in doc["@graph"]]
    assert types == ["Organization", "WebSite", "WebPage", "FAQPage"]
    org = doc["@graph"][0]
    assert org["email"] == "info@example.com"          # real fact kept
    assert org["sameAs"] == ["https://www.linkedin.com/company/example"]
    assert "TODO" in org["address"]["streetAddress"]   # unknown stays TODO
    faq = doc["@graph"][3]
    assert faq["mainEntity"][0]["name"] == "What areas do you cover?"
    assert "TODO" in faq["mainEntity"][0]["acceptedAnswer"]["text"]
    # Freshness must never be faked with a generated date.
    assert "TODO" in doc["@graph"][2]["dateModified"]


def test_schema_without_questions_has_no_faq():
    f = extract_page_facts(HTML_BARE, "https://bare.example/")
    assert "FAQPage" not in build_schema_suggestions(f)


def test_bundle_files_and_fixes_md_ties_to_audit():
    f = extract_page_facts(HTML, "https://example.com/")
    report = AuditReport(
        url="https://example.com/", score=55.0, band="AI-competitive",
        results=[CheckResult("llms.exists", "llms_txt", "fail", 0, 8,
                             "/llms.txt missing"),
                 CheckResult("meta.basics", "meta_i18n", "pass", 5, 5, "ok")])
    bundle = build_fix_bundle(f, report=report)
    assert set(bundle.files) == {"llms.txt", "robots-ai-snippet.txt",
                                 "schema-suggestions.jsonld", "FIXES.md"}
    fixes = bundle.files["FIXES.md"]
    assert "55.0/100" in fixes
    assert "llms.exists" in fixes
    assert "meta.basics" not in fixes           # only warn/fail listed
    assert bundle.to_dict()["error"] is None
