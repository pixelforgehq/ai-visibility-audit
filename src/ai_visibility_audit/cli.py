"""Command-line interface.

Usage:
    ai-visibility-audit https://example.com
    ai-visibility-audit example.com --lang ar --format md -o report.md
    ai-visibility-audit https://example.com --format json --fail-under 70
    ai-visibility-audit https://example.com --fix            # draft fix files
    ai-visibility-audit mcp                                  # MCP stdio server
"""

from __future__ import annotations

import argparse
import os
import sys

from . import __version__
from .audit import run_audit, run_site_audit
from .compare import build_comparison
from .fix import generate_fixes
from .messages import t
from .report import (to_compare_markdown, to_compare_text, to_json, to_markdown,
                     to_site_markdown, to_site_text, to_text)



def _write_fixes(url: str, directory: str, timeout: float, report,
                 force: bool) -> int:
    """Generate the --fix bundle and write it; never clobber silently."""
    bundle = generate_fixes(url, timeout=timeout, report=report)
    if bundle.error:
        print(f"--fix: {bundle.error}", file=sys.stderr)
        return 2
    existing = [name for name in bundle.files
                if os.path.exists(os.path.join(directory, name))]
    if existing and not force:
        print(f"--fix: refusing to overwrite {', '.join(sorted(existing))} "
              f"in {directory}/ (pass --force to replace them)",
              file=sys.stderr)
        return 2
    os.makedirs(directory, exist_ok=True)
    for name, content in bundle.files.items():
        with open(os.path.join(directory, name), "w", encoding="utf-8") as f:
            f.write(content if content.endswith("\n") else content + "\n")
    # stderr, so --format json on stdout stays machine-parseable.
    print(f"Fix drafts written to {directory}/: "
          + ", ".join(sorted(bundle.files))
          + " — review the TODOs before publishing anything.",
          file=sys.stderr)
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["mcp"]:
        from .mcp_server import main as mcp_main
        return mcp_main(argv[1:])
    p = argparse.ArgumentParser(
        prog="ai-visibility-audit",
        description="Audit how visible a website is to AI answer engines "
                    "(ChatGPT, Claude, Gemini, Perplexity): robots.txt, llms.txt, "
                    "structured data, freshness, fact density — in English and Arabic.")
    p.add_argument("url", help="Site or page URL to audit (https:// added if missing); "
                               "or the literal 'mcp' to run the MCP stdio server")
    p.add_argument("--lang", choices=["en", "ar"], default="en",
                   help="Report language (default: en)")
    p.add_argument("--format", choices=["text", "md", "json"], default="text",
                   help="Output format (default: text)")
    p.add_argument("-o", "--output", help="Write the report to this file instead of stdout")
    p.add_argument("--timeout", type=float, default=15.0, help="Per-request timeout in seconds")
    p.add_argument("--no-live-bots", action="store_true",
                   help="Skip the live fetch test with AI bot user-agents")
    p.add_argument("--site", action="store_true",
                   help="Audit the whole site: discover pages from the sitemap and audit each one")
    p.add_argument("--max-pages", type=int, default=20,
                   help="With --site: maximum number of sitemap pages to audit (default: 20)")
    p.add_argument("--sitemap", default=None,
                   help="With --site: use this sitemap URL instead of auto-discovery")
    p.add_argument("--compare", action="append", default=[], metavar="URL",
                   help="Audit a competitor URL too and produce a head-to-head comparison "
                        "report (repeatable). Works with and without --site.")
    p.add_argument("--fix", nargs="?", const="ai-visibility-fixes", default=None,
                   metavar="DIR",
                   help="Also draft fix files (llms.txt, robots AI snippet, "
                        "schema suggestions, FIXES.md) into DIR "
                        "(default: ai-visibility-fixes/). Drafts for human "
                        "review; unknowns are TODO placeholders, never invented.")
    p.add_argument("--force", action="store_true",
                   help="With --fix: overwrite existing files in DIR")
    p.add_argument("--fail-under", type=float, default=None,
                   help="Exit with code 1 if the score is below this value (for CI)")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = p.parse_args(argv)

    def _run(u):
        if args.site:
            return run_site_audit(u, timeout=args.timeout,
                                  live_bots=not args.no_live_bots,
                                  max_pages=args.max_pages, sitemap_url=args.sitemap,
                                  lang=args.lang)
        return run_audit(u, timeout=args.timeout, live_bots=not args.no_live_bots,
                         lang=args.lang)

    report = _run(args.url)
    if args.compare:
        rivals = [_run(u) for u in args.compare]
        comp = build_comparison(report, rivals)
        if args.format == "json":
            import json as _json
            out = _json.dumps(comp.to_dict(), indent=2, ensure_ascii=False)
        elif args.format == "md":
            out = to_compare_markdown(comp, args.lang)
        else:
            out = to_compare_text(comp, args.lang)
    elif args.site:
        if args.format == "json":
            out = to_json(report)
        elif args.format == "md":
            out = to_site_markdown(report, args.lang)
        else:
            out = to_site_text(report, args.lang)
    else:
        render = {"text": to_text, "md": to_markdown, "json": to_json}[args.format]
        out = render(report, args.lang) if args.format != "json" else render(report)

    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(out if out.endswith("\n") else out + "\n")
        print(t(args.lang, "cli.report_written", path=args.output,
                score=report.score, band=report.band))
    else:
        print(out)

    if report.error:
        return 2
    if args.fix is not None:
        rc = _write_fixes(args.url, args.fix, args.timeout, report, args.force)
        if rc:
            return rc
    if args.fail_under is not None and report.score < args.fail_under:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
