"""Fetcher tests — a real local HTTP server, no external network.

Covers the two transport bugs fixed on this branch:
  * a valid short response (robots.txt, llms.txt) used to be discarded as a
    "suspiciously small response" and reported as unfetchable;
  * a page without a closing </html> (legal HTML5) used to be treated as a
    truncated stream, costing five identical GETs and dropping its headers.
"""

import http.server
import os
import sys
import threading

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from ai_visibility_audit import fetcher
from ai_visibility_audit.checks import check_robots
from ai_visibility_audit.fetcher import fetch

# A realistic robots.txt that is under the old 200-byte cutoff.
SHORT_ROBOTS = (
    "User-agent: *\n"
    "Allow: /\n"
    "\n"
    "User-agent: GPTBot\n"
    "Allow: /\n"
    "\n"
    "User-agent: ClaudeBot\n"
    "Allow: /\n"
    "\n"
    "User-agent: PerplexityBot\n"
    "Allow: /\n"
)

SHORT_LLMS = "# Example Co\n\n> Factual one-line summary.\n\n## Contact\n- [Contact](https://example.com/contact)\n"

PAGE_NO_CLOSING_HTML = (
    '<!doctype html><html lang="en"><head><title>Valid HTML5 Without A Closing Tag</title>'
    '<meta name="description" content="HTML5 does not require the closing html element, '
    'and many real pages omit it."></head><body><h1>No closing tag</h1>'
    '<p>This page is complete even though it never closes the html element.</p>'
)

ROUTES: dict[str, tuple] = {}   # path -> (status, headers, body, declared_length)
REQUESTS: list[str] = []        # every path requested, in order


class _Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        REQUESTS.append(self.path)
        spec = ROUTES.get(self.path)
        if spec is None:
            self.send_response(404)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        status, headers, body, declared = spec
        self.send_response(status)
        for key, value in headers.items():
            self.send_header(key, value)
        self.send_header("Content-Length", str(len(body) if declared is None else declared))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):  # keep pytest output clean
        pass


@pytest.fixture
def site():
    ROUTES.clear()
    REQUESTS.clear()
    httpd = http.server.HTTPServer(("127.0.0.1", 0), _Handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{httpd.server_address[1]}"
    finally:
        httpd.shutdown()
        httpd.server_close()
        thread.join(timeout=5)


@pytest.fixture
def no_retry_sleep(monkeypatch):
    """Skip the 0.8s backoff so retry paths stay fast in the suite."""
    monkeypatch.setattr(fetcher.time, "sleep", lambda *_: None)


def _serve(path, status=200, body="", headers=None, declared=None):
    ROUTES[path] = (status, headers or {}, body.encode() if isinstance(body, str) else body, declared)


def test_short_robots_txt_is_fetched_not_discarded(site):
    assert len(SHORT_ROBOTS) < 200  # the old size cutoff that caused the bug
    _serve("/robots.txt", body=SHORT_ROBOTS)
    result = fetch(site + "/robots.txt")
    assert result.status == 200
    assert result.error is None
    assert "User-agent: GPTBot" in result.body


def test_short_robots_txt_scores_as_present(site):
    """The regression that mattered: a short robots.txt lost 6 points."""
    _serve("/robots.txt", body=SHORT_ROBOTS)
    results = check_robots(fetch(site + "/robots.txt"))
    exists = [r for r in results if r.id == "robots.exists"][0]
    assert exists.status == "pass"
    assert exists.points == 6


def test_short_llms_txt_is_fetched_not_discarded(site):
    assert len(SHORT_LLMS) < 200
    _serve("/llms.txt", body=SHORT_LLMS)
    result = fetch(site + "/llms.txt")
    assert result.status == 200 and result.error is None
    assert "Example Co" in result.body


def test_empty_200_body_is_treated_as_transport_failure(site, no_retry_sleep):
    """The case the old size check was reaching for, kept explicitly."""
    _serve("/empty", body="")
    result = fetch(site + "/empty")
    assert result.status is None
    assert "empty response body" in result.error
    assert REQUESTS.count("/empty") == 5


def test_page_without_closing_html_is_not_treated_as_truncated(site):
    _serve("/no-close", body=PAGE_NO_CLOSING_HTML,
           headers={"Last-Modified": "Mon, 01 Dec 2026 10:00:00 GMT"})
    result = fetch(site + "/no-close")
    assert result.status == 200
    assert result.error is None          # no false "truncated" caveat
    assert result.truncated is False
    assert result.headers["last-modified"] == "Mon, 01 Dec 2026 10:00:00 GMT"
    assert REQUESTS.count("/no-close") == 1   # one GET, not five


def test_truncated_response_keeps_headers_and_body(site, no_retry_sleep):
    """A genuinely cut stream is still audited, but its headers must survive."""
    _serve("/cut", body="<html><body>" + "x" * 300,
           headers={"Last-Modified": "Mon, 01 Dec 2026 10:00:00 GMT"}, declared=5000)
    result = fetch(site + "/cut")
    assert "truncated" in (result.error or "")
    assert result.truncated is True
    assert result.body                     # partial body kept
    assert result.headers["last-modified"] == "Mon, 01 Dec 2026 10:00:00 GMT"
    assert REQUESTS.count("/cut") == 5


def test_fetch_rejects_non_http_schemes():
    from ai_visibility_audit.fetcher import fetch
    for url in ("file:///etc/passwd", "ftp://example.com/x", "https://user:pass@example.com/"):
        result = fetch(url, timeout=1)
        assert result.status is None
        assert result.error
