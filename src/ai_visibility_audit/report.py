"""Human-readable reports in English and Arabic (Markdown + plain text)."""

from __future__ import annotations

import json

from .audit import AuditReport, CATEGORY_MAX
from .messages import pages_phrase

LABELS = {
    "en": {
        "title": "AI Visibility Audit",
        "score": "Score",
        "band": "Band",
        "categories": "Category scores",
        "checks": "Checks",
        "fix_first": "Fix first",
        "cat": {
            "crawler_access": "Crawler access (robots.txt + live bot fetch)",
            "llms_txt": "llms.txt",
            "structured_data": "Structured data (JSON-LD)",
            "legibility": "Content legibility in raw HTML",
            "freshness": "Freshness signals",
            "entity_facts": "Entity fact density",
            "meta_i18n": "Meta & language basics",
        },
        "icon": {"pass": "PASS", "warn": "WARN", "fail": "FAIL"},
    },
    "ar": {
        "title": "فحص الظهور في إجابات الذكاء الاصطناعي",
        "score": "الدرجة",
        "band": "التصنيف",
        "categories": "درجات الأقسام",
        "checks": "الفحوصات",
        "fix_first": "أصلح أولًا",
        "cat": {
            "crawler_access": "وصول الزواحف (robots.txt + تجربة حية ببوتات الذكاء الاصطناعي)",
            "llms_txt": "ملف llms.txt",
            "structured_data": "البيانات المنظمة (JSON-LD)",
            "legibility": "قابلية قراءة المحتوى في HTML الخام",
            "freshness": "إشارات حداثة المحتوى",
            "entity_facts": "كثافة حقائق الكيان (هاتف/عنوان/حسابات)",
            "meta_i18n": "أساسيات الميتا واللغة",
        },
        "icon": {"pass": "ناجح", "warn": "تحذير", "fail": "فاشل"},
    },
}


def _labels(lang: str) -> dict:
    return LABELS.get(lang, LABELS["en"])


def to_json(report: AuditReport) -> str:
    return json.dumps(report.to_dict(), indent=2, ensure_ascii=False)


def to_markdown(report: AuditReport, lang: str = "en") -> str:
    L = _labels(lang)
    lines = [f"# {L['title']}: {report.url}", "",
             f"**{L['score']}: {report.score}/100 — {L['band']}: {report.band}**", ""]
    if report.error:
        lines += [f"> {report.error}", ""]
        return "\n".join(lines)
    lines += [f"## {L['categories']}", ""]
    for cat, max_pts in CATEGORY_MAX.items():
        got = report.category_scores.get(cat, 0)
        lines.append(f"- {L['cat'][cat]}: **{got}/{max_pts}**")
    lines += ["", f"## {L['checks']}", ""]
    for r in report.results:
        lines.append(f"- [{L['icon'][r.status]}] **{r.id}** ({r.points}/{r.max_points}) — {r.message}")
    fails = [r for r in report.results if r.status == "fail"]
    warns = [r for r in report.results if r.status == "warn"]
    if fails or warns:
        lines += ["", f"## {L['fix_first']}", ""]
        for r in fails + warns:
            lines.append(f"1. **{r.id}** — {r.message}")
    return "\n".join(lines) + "\n"


def to_text(report: AuditReport, lang: str = "en") -> str:
    """Plain-text report, rendered directly.

    This used to be `to_markdown().replace("# ", "")`, which left a stray hash
    on every heading (`## Category scores` -> `#Category scores`). Text output
    is built here instead, so the two formats cannot drift apart in content.
    """
    L = _labels(lang)
    lines = [f"{L['title']}: {report.url}", "",
             f"{L['score']}: {report.score}/100 — {L['band']}: {report.band}", ""]
    if report.error:
        lines += [report.error, ""]
        return "\n".join(lines) + "\n"
    lines += [L["categories"], ""]
    for cat, max_pts in CATEGORY_MAX.items():
        lines.append(f"- {L['cat'][cat]}: {report.category_scores.get(cat, 0)}/{max_pts}")
    lines += ["", L["checks"], ""]
    for r in report.results:
        lines.append(f"- [{L['icon'][r.status]}] {r.id} ({r.points}/{r.max_points}) — {r.message}")
    fails = [r for r in report.results if r.status == "fail"]
    warns = [r for r in report.results if r.status == "warn"]
    if fails or warns:
        lines += ["", L["fix_first"], ""]
        for i, r in enumerate(fails + warns, 1):
            lines.append(f"{i}. {r.id} — {r.message}")
    return "\n".join(lines) + "\n"


# ------------------------------------------------------------------ site reports

SITE_LABELS = {
    "en": {
        "title": "AI Visibility Site Audit", "pages": "Pages (weakest first)",
        "site_level": "Site-level checks", "avg": "Average page score",
        "weakest": "Weakest pages to fix first",
        "page": "Page", "score_of": "Score /60",
    },
    "ar": {
        "title": "فحص ظهور الموقع بالكامل في إجابات الذكاء الاصطناعي",
        "pages": "الصفحات (الأضعف أولًا)", "site_level": "فحوصات مستوى الموقع",
        "avg": "متوسط درجة الصفحات",
        "weakest": "أضعف الصفحات — أصلحها أولًا", "page": "الصفحة", "score_of": "الدرجة /60",
    },
}


def to_site_markdown(report, lang: str = "en") -> str:
    L = _labels(lang)
    S = SITE_LABELS.get(lang, SITE_LABELS["en"])
    lines = [f"# {S['title']}: {report.url}", "",
             f"**{L['score']}: {report.score}/100 — {L['band']}: {report.band}**", ""]
    if report.error:
        lines += [f"> {report.error}", ""]
        return "\n".join(lines)
    if report.discovery_error:
        lines += [f"> {report.discovery_error}", ""]
    counted = report.counted_pages
    if counted:
        avg = sum(p.score for p in counted) / len(counted)
        lines += [f"{pages_phrase(lang, len(counted))} — {S['avg']}: **{avg:.1f}/60**", ""]
    lines += [f"## {S['site_level']}", ""]
    for r in report.site_results:
        lines.append(f"- [{L['icon'][r.status]}] **{r.id}** ({r.points}/{r.max_points}) — {r.message}")
    lines += ["", f"## {S['pages']}", "",
              f"| {S['page']} | {S['score_of']} |", "|---|---|"]
    for p in sorted(report.pages, key=lambda p: p.score):
        if not p.counted and p.error and not p.results:
            # Transport failure, not a bad page: never present it as a 0.
            lines.append(f"| {p.url} | — (fetch failed: {p.error}) |")
        else:
            note = f" ({p.error})" if p.error else ""
            lines.append(f"| {p.url} | {p.score}{note} |")
    weak = [p for p in sorted(report.pages, key=lambda p: p.score)
            if any(r.status == "fail" for r in p.results)][:5]
    if weak:
        lines += ["", f"## {S['weakest']}", ""]
        for p in weak:
            fails = [r for r in p.results if r.status == "fail"]
            lines.append(f"### {p.url} — {p.score}/60")
            for r in fails:
                lines.append(f"- **{r.id}** — {r.message}")
            lines.append("")
    return "\n".join(lines) + "\n"


def to_site_text(report, lang: str = "en") -> str:
    """Plain-text site report, rendered directly (see to_text)."""
    L = _labels(lang)
    S = SITE_LABELS.get(lang, SITE_LABELS["en"])
    lines = [f"{S['title']}: {report.url}", "",
             f"{L['score']}: {report.score}/100 — {L['band']}: {report.band}", ""]
    if report.error:
        lines += [report.error, ""]
        return "\n".join(lines) + "\n"
    if report.discovery_error:
        lines += [report.discovery_error, ""]
    counted = report.counted_pages
    if counted:
        avg = sum(p.score for p in counted) / len(counted)
        lines += [f"{pages_phrase(lang, len(counted))} — {S['avg']}: {avg:.1f}/60", ""]
    lines += [S["site_level"], ""]
    for r in report.site_results:
        lines.append(f"- [{L['icon'][r.status]}] {r.id} ({r.points}/{r.max_points}) — {r.message}")
    lines += ["", S["pages"], ""]
    for p in sorted(report.pages, key=lambda p: p.score):
        if not p.counted and p.error and not p.results:
            lines.append(f"- {p.url} — fetch failed: {p.error}")
        else:
            note = f" ({p.error})" if p.error else ""
            lines.append(f"- {p.url} — {p.score}/60{note}")
    weak = [p for p in sorted(report.pages, key=lambda p: p.score)
            if any(r.status == "fail" for r in p.results)][:5]
    if weak:
        lines += ["", S["weakest"], ""]
        for p in weak:
            fails = [r for r in p.results if r.status == "fail"]
            lines.append(f"{p.url} — {p.score}/60")
            for r in fails:
                lines.append(f"- {r.id} — {r.message}")
            lines.append("")
    return "\n".join(lines) + "\n"


# ------------------------------------------------------------------ comparison reports

COMPARE_LABELS = {
    "en": {
        "title": "AI Visibility Comparison", "scores": "Scores",
        "site": "Site", "score": "Score", "band": "Band",
        "categories": "Categories — you vs rival", "category": "Category",
        "you": "You", "rival": "Rival", "delta": "Δ (rival − you)",
        "you_win": "Checks where YOU win", "they_win": "Checks where THEY win — your action list",
        "tied": "Tied checks", "verdict_ahead": "Verdict: you are ahead by",
        "verdict_behind": "Verdict: you are BEHIND by", "points": "points",
        "verdict_tied": "Verdict: dead tie at",
    },
    "ar": {
        "title": "مقارنة الظهور في إجابات الذكاء الاصطناعي", "scores": "الدرجات",
        "site": "الموقع", "score": "الدرجة", "band": "التصنيف",
        "categories": "الأقسام — أنت ضد المنافس", "category": "القسم",
        "you": "أنت", "rival": "المنافس", "delta": "الفرق (المنافس − أنت)",
        "you_win": "فحوصات أنت الفائز فيها", "they_win": "فحوصات المنافس الفائز فيها — دي قائمة شغلك",
        "tied": "فحوصات متعادلة", "verdict_ahead": "الحكم: أنت متقدم بـ",
        "verdict_behind": "الحكم: أنت متأخر بـ", "points": "نقطة",
        "verdict_tied": "الحكم: تعادل تام عند",
    },
}


def to_compare_markdown(comp, lang: str = "en") -> str:
    L = _labels(lang)
    C = COMPARE_LABELS.get(lang, COMPARE_LABELS["en"])
    main = comp.main
    lines = [f"# {C['title']}", "",
             f"| {C['site']} | {C['score']} | {C['band']} |", "|---|---|---|",
             f"| **{main.url}** | **{main.score}** | {main.band} |"]
    for r in comp.rivals:
        lines.append(f"| {r.url} | {r.score} | {r.band} |")
    for rep in [main] + list(comp.rivals):
        if rep.error:
            lines += ["", f"> ⚠️ {rep.url}: {rep.error} — "
                      "its 0 is a failed fetch, NOT a measured score. "
                      "Do not read the verdict below as real for this site."]
    for rival in comp.rivals:
        if main.error or rival.error:
            lines += ["", f"## {main.url} vs {rival.url}", "",
                      "Comparison unavailable: one of the two sites could not be fetched."]
            continue
        delta = round(rival.score - main.score, 1)
        lines += ["", f"## {main.url} vs {rival.url}", ""]
        if delta < 0:
            lines.append(f"**{C['verdict_ahead']} {abs(delta)} {C['points']}** ({main.score} vs {rival.score})")
        elif delta > 0:
            lines.append(f"**{C['verdict_behind']} {delta} {C['points']}** ({main.score} vs {rival.score})")
        else:
            lines.append(f"**{C['verdict_tied']} {main.score}**")
        lines += ["", f"### {C['categories']}", "",
                  f"| {C['category']} | {C['you']} | {C['rival']} | {C['delta']} |",
                  "|---|---|---|---|"]
        deltas = comp.category_deltas(rival)
        from .audit import CATEGORY_MAX
        for cat, max_pts in CATEGORY_MAX.items():
            m = main.categories.get(cat, (0, max_pts))[0]
            rv = rival.categories.get(cat, (0, max_pts))[0]
            d = deltas[cat]
            sign = f"+{d}" if d > 0 else str(d)
            lines.append(f"| {L['cat'][cat]} | {m}/{max_pts} | {rv}/{max_pts} | {sign} |")
        outcomes = comp.check_outcomes(rival)
        if outcomes["wins"]:
            lines += ["", f"### {C['you_win']} ({len(outcomes['wins'])})", ""]
            lines += [f"- {cid}" for cid in outcomes["wins"]]
        if outcomes["losses"]:
            lines += ["", f"### {C['they_win']} ({len(outcomes['losses'])})", ""]
            lines += [f"- {cid}" for cid in outcomes["losses"]]
        if outcomes["ties"]:
            lines += ["", f"### {C['tied']} ({len(outcomes['ties'])})", ""]
            lines += [f"- {cid}" for cid in outcomes["ties"]]
    return "\n".join(lines) + "\n"


def to_compare_text(comp, lang: str = "en") -> str:
    """Plain-text comparison report, rendered directly (see to_text)."""
    L = _labels(lang)
    C = COMPARE_LABELS.get(lang, COMPARE_LABELS["en"])
    main = comp.main
    lines = [C["title"], "", C["scores"], "",
             f"- {main.url} — {main.score}/100 ({main.band})"]
    for r in comp.rivals:
        lines.append(f"- {r.url} — {r.score}/100 ({r.band})")
    for rep in [main] + list(comp.rivals):
        if rep.error:
            lines += ["", f"! {rep.url}: {rep.error} — "
                          "its 0 is a failed fetch, NOT a measured score. "
                          "Do not read the verdict below as real for this site."]
    for rival in comp.rivals:
        lines += ["", f"{main.url} vs {rival.url}", ""]
        if main.error or rival.error:
            lines.append("Comparison unavailable: one of the two sites could not be fetched.")
            continue
        delta = round(rival.score - main.score, 1)
        if delta < 0:
            lines.append(f"{C['verdict_ahead']} {abs(delta)} {C['points']} ({main.score} vs {rival.score})")
        elif delta > 0:
            lines.append(f"{C['verdict_behind']} {delta} {C['points']} ({main.score} vs {rival.score})")
        else:
            lines.append(f"{C['verdict_tied']} {main.score}")
        lines += ["", C["categories"], ""]
        deltas = comp.category_deltas(rival)
        for cat, max_pts in CATEGORY_MAX.items():
            m = main.categories.get(cat, (0, max_pts))[0]
            rv = rival.categories.get(cat, (0, max_pts))[0]
            d = deltas[cat]
            sign = f"+{d}" if d > 0 else str(d)
            lines.append(f"- {L['cat'][cat]}: {m}/{max_pts} vs {rv}/{max_pts} (Δ {sign})")
        outcomes = comp.check_outcomes(rival)
        for key, header in (("wins", C["you_win"]), ("losses", C["they_win"]), ("ties", C["tied"])):
            if outcomes[key]:
                lines += ["", f"{header} ({len(outcomes[key])})", ""]
                lines += [f"- {cid}" for cid in outcomes[key]]
    return "\n".join(lines) + "\n"
