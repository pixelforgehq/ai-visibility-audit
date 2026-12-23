"""Minimal stdlib HTTP fetcher. No third-party dependencies, ever."""

from __future__ import annotations

import gzip
import http.client
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib
from dataclasses import dataclass, field

DEFAULT_UA = "ai-visibility-audit/0.4 (+https://github.com/pixelforgehq/ai-visibility-audit)"
MAX_BODY_BYTES = 2_000_000
MAX_DECOMPRESSED_BYTES = 10_000_000


@dataclass
class FetchResult:
    url: str
    status: int | None = None
    headers: dict = field(default_factory=dict)
    body: str = ""
    error: str | None = None
    truncated: bool = False

    @property
    def ok(self) -> bool:
        return self.status is not None and 200 <= self.status < 300


def _read_body(resp, limit: int) -> tuple[bytes, bool]:
    """Read a response body, tolerating proxies that truncate the stream
    (http.client.IncompleteRead still carries the partial body).

    Returns (body, truncated)."""
    try:
        return resp.read(limit), False
    except http.client.IncompleteRead as e:
        return (e.partial or b""), True


def _fetch_once(url: str, user_agent: str, timeout: float) -> FetchResult:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return FetchResult(url=url, error="only http/https URLs are supported")
    if parsed.username or parsed.password:
        return FetchResult(url=url, error="URLs with embedded credentials are not supported")
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": user_agent,
            "Accept": "text/html,text/plain,application/xml,*/*",
            "Accept-Language": "en,ar;q=0.8",
            # Compressed bodies are far less likely to be truncated by
            # intermediaries, and a cut gzip stream fails loudly on
            # decompression instead of silently yielding half a page.
            "Accept-Encoding": "gzip, deflate",
        },
    )
    ctx = ssl.create_default_context()
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
            raw, truncated = _read_body(resp, 2_000_000)
            headers = {k.lower(): v for k, v in resp.headers.items()}
            encoding = headers.get("content-encoding", "").lower()
            if "gzip" in encoding or "deflate" in encoding:
                try:
                    decompressor = zlib.decompressobj(16 + zlib.MAX_WBITS) if "gzip" in encoding else zlib.decompressobj()
                    raw = decompressor.decompress(raw, MAX_DECOMPRESSED_BYTES + 1)
                    if len(raw) > MAX_DECOMPRESSED_BYTES or decompressor.unconsumed_tail:
                        return FetchResult(url=url, status=resp.status, headers=headers, body="", truncated=True, error="decompressed body exceeds size limit")
                except Exception:
                    # Cut or corrupt compressed stream: report it as truncated so
                    # the retry loop runs, instead of auditing garbage bytes.
                    return FetchResult(url=url, status=resp.status, headers=headers,
                                       body="", truncated=True,
                                       error="corrupt or truncated compressed body")
                headers.pop("content-length", None)  # now refers to compressed size
            declared = headers.get("content-length")
            if declared and declared.isdigit() and len(raw) < int(declared):
                # Truncated stream (some proxies cut long responses short).
                truncated = True
            charset = resp.headers.get_content_charset() or "utf-8"
            return FetchResult(
                url=url,
                status=resp.status,
                headers=headers,
                body=raw.decode(charset, errors="replace"),
                truncated=truncated,
            )
    except urllib.error.HTTPError as e:  # 4xx/5xx still carry a body worth auditing
        try:
            raw = _read_body(e, 500_000)[0]
            body = raw.decode("utf-8", errors="replace")
        except Exception:
            body = ""
        return FetchResult(
            url=url,
            status=e.code,
            headers={k.lower(): v for k, v in (e.headers.items() if e.headers else [])},
            body=body,
            error=f"HTTP {e.code}",
        )


def fetch(url: str, user_agent: str = DEFAULT_UA, timeout: float = 15.0) -> FetchResult:
    """Fetch a URL, following redirects, returning body text even on HTTP errors.

    Retries (up to 5 attempts) on transient transport errors — TLS handshake
    timeouts, resets, and streams truncated by intermediaries (a common
    chunked-response failure where the terminating chunk never arrives).
    Real-world CDNs and proxies flake often enough that a single attempt
    would produce false 'site unreachable' verdicts.

    Size is never a failure signal: a valid robots.txt or llms.txt can be a
    few dozen bytes. Only an empty body is treated as a transport failure.
    """
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username or parsed.password:
        return FetchResult(url=url, error="only http/https URLs without embedded credentials are supported")
    last_error: str | None = None
    best_partial: FetchResult | None = None
    for attempt in range(5):
        try:
            result = _fetch_once(url, user_agent, timeout)
            if result.status is not None:
                if result.truncated:
                    last_error = result.error or "response truncated by an intermediary"
                    if best_partial is None or len(result.body) > len(best_partial.body):
                        best_partial = result
                    if attempt < 4:
                        time.sleep(0.8)
                    continue
                if result.ok and result.status == 200 and not result.body.strip():
                    # An intermediary returned an empty 200 — that is a
                    # transport failure, not a real (short) resource. Retry,
                    # don't audit it. A small body is *not* a failure: short
                    # robots.txt and llms.txt files are normal.
                    last_error = "empty response body on HTTP 200"
                    if attempt < 4:
                        time.sleep(0.8)
                    continue
                return result
            last_error = result.error
        except Exception as e:  # DNS, TLS, timeout, ...
            last_error = f"{type(e).__name__}: {e}"
        if attempt < 4:
            time.sleep(0.8)
    if best_partial is not None and best_partial.body.strip():
        # A truncated page is still more truthful than no page — audit it,
        # keep the headers (Last-Modified, content-type) so freshness and
        # charset checks still see them, and flag the caveat in the error
        # field so reports can say so.
        return FetchResult(url=best_partial.url, status=best_partial.status,
                           headers=best_partial.headers, body=best_partial.body,
                           truncated=True,
                           error="response truncated; audit ran on a partial body")
    return FetchResult(url=url, status=None, error=last_error)
