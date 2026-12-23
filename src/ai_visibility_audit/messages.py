"""User-facing message catalog: English and Arabic.

Every string a user reads in text, Markdown or JSON output lives here, so a
report language is a property of the run rather than of the renderer.

Rules kept deliberately:
  * Check ids (``robots.exists``), program names and technical tokens
    (``robots.txt``, ``llms.txt``, ``JSON-LD``, ``GPTBot``, header names,
    HTTP status codes, URLs) stay in Latin script in both languages: they are
    what a reader searches for and what a server logs.
  * English is the default and is byte-for-byte the pre-i18n output; the
    English templates are the single source of truth and every lookup falls
    back to them.
  * Arabic is Modern Standard Arabic written for a technical reader, matching
    the register of the report labels in ``report.py``.
"""

from __future__ import annotations

BANDS = {
    "en": {
        "native": "AI-native",
        "legible": "Fully legible",
        "competitive": "AI-competitive",
        "partial": "Partially visible",
        "invisible": "AI-invisible",
    },
    "ar": {
        "native": "جاهز للذكاء الاصطناعي",
        "legible": "مقروء بالكامل",
        "competitive": "منافس في إجابات الذكاء الاصطناعي",
        "partial": "ظهور جزئي",
        "invisible": "غير ظاهر للذكاء الاصطناعي",
    },
}

# Fragments are the small pieces that make up list-valued messages: the facts
# found on a page, the meta tags present, the gaps in an llms.txt.
#
# Two kinds of key live here:
#   * the English display string itself ("phone", "sameAs profiles"), because
#     those strings also appear in the JSON `details` field and must not
#     change for English users. The English map is therefore an identity map.
#   * template keys used only inside a message ("no_h1", "few_links").
FRAGMENTS = {
    "en": {
        "phone": "phone",
        "email": "email",
        "address": "address",
        "sameAs profiles": "sameAs profiles",
        "opening hours": "opening hours",
        "title": "title",
        "title (length off)": "title (length off)",
        "meta description": "meta description",
        "canonical": "canonical",
        "OpenGraph": "OpenGraph",
        "WARNING: Arabic-majority page without dir=rtl":
            "WARNING: Arabic-majority page without dir=rtl",
        "lang_value": "lang={arg}",
        "no_h1": "no H1 title",
        "few_links": "only {arg} links (aim for 5+)",
        "no_links": "no markdown links to key pages",
        "one_section": "only one section",
    },
    "ar": {
        "phone": "الهاتف",
        "email": "البريد الإلكتروني",
        "address": "العنوان",
        "sameAs profiles": "روابط الحسابات (sameAs)",
        "opening hours": "ساعات العمل",
        "title": "العنوان",
        "title (length off)": "العنوان (طوله غير مناسب)",
        "meta description": "وصف الميتا",
        "canonical": "canonical",
        "OpenGraph": "OpenGraph",
        "WARNING: Arabic-majority page without dir=rtl":
            "تحذير: صفحة أغلبها عربي بدون dir=rtl",
        "lang_value": "lang={arg}",   # the HTML attribute name stays Latin
        "no_h1": "لا يوجد عنوان H1",
        "few_links": "الروابط: {arg} فقط (الهدف 5 أو أكثر)",
        "no_links": "لا روابط Markdown للصفحات الأساسية",
        "one_section": "قسم واحد فقط",
    },
}

JOINERS = {
    "en": {"comma": ", ", "semicolon": "; "},
    "ar": {"comma": "، ", "semicolon": "؛ "},
}

MESSAGES = {
    "en": {
        # robots.txt
        "robots.exists.fail": "robots.txt could not be fetched",
        "robots.exists.warn": "robots.txt returned HTTP {status} — crawlers treat a missing file as 'allow all', but explicit rules are safer",
        "robots.exists.pass": "robots.txt present",
        "robots.ai_bots.fail": "robots.txt blocks AI crawlers: {bots}",
        "robots.ai_bots.pass_many": "No AI crawler is blocked; {count} bots are named explicitly ({bots}…) — best practice",
        "robots.ai_bots.pass_some": "No AI crawler is blocked; {count} named explicitly. Naming the major bots explicitly protects you if the wildcard rule ever changes",
        "robots.ai_bots.warn_none": "No AI crawler is blocked, but none is named either — access relies on the wildcard rule alone",
        "robots.ai_bots.warn_partial": "robots.txt blocks AI crawlers at / but allows {paths} — {bots} can only reach the allowed paths",
        # live bot access
        "bots.live_access.pass": "Homepage is actually served (HTTP 200, real content) to GPTBot, ClaudeBot, PerplexityBot and Googlebot",
        "bots.live_access.fail": "Homepage is NOT served to any tested AI bot (blocked or challenge page) — AI engines cannot read the site at all",
        "bots.live_access.warn": "Homepage not properly served to: {bots}",
        "bots.live_access.skipped": "Live bot-access test skipped (--no-live-bots); scored neutral",
        # llms.txt
        "llms.exists.fail": "/llms.txt missing or not served (HTTP {status}) — this file is the map AI engines read first",
        "llms.exists.fail_html": "/llms.txt returns an HTML page (SPA fallback), not a real llms.txt file",
        "llms.exists.pass": "/llms.txt present and served as text",
        "llms.quality": "llms.txt quality: {words} words, {links} links, {sections} sections",
        "llms.quality_missing": " — missing: {notes}",
        "llms.full": "/llms-full.txt also present (bonus, unscored)",
        # structured data
        "schema.present.fail": "No JSON-LD structured data found — AI engines get no machine-readable facts about the business",
        "schema.present.pass": "JSON-LD present ({count} blocks, types: {types})",
        "schema.entity.pass": "Entity schema ({types}) present with address/contact/sameAs facts",
        "schema.entity.warn": "Entity schema ({types}) present but thin — add address, telephone and sameAs profile links",
        "schema.entity.fail": "No Organization/LocalBusiness schema — the single most useful block for AI answers about a business",
        "schema.coverage.some": "Supporting schema: {extras}",
        "schema.coverage.none": "Supporting schema: none of WebSite/WebPage/FAQPage",
        # freshness
        "freshness.fail": "No freshness signal anywhere (no dateModified in schema, no <time>, no Last-Modified) — AI engines discount content they cannot date",
        "freshness.future": "Freshness date {date} is in the FUTURE — a faked or wrong date destroys trust; use the real last-edit date",
        "freshness.pass": "Freshness signal present, latest {date} ({age})",
        "freshness.old": "Freshness signal is old: {date} ({age}) — update content and its dateModified together",
        "freshness.very_old": "Freshness signal is very old: {date} ({age})",
        # content legibility
        "content.words.pass": "{words:,} words readable in raw HTML — content does not depend on JavaScript to exist",
        "content.words.warn": "Only {words} words in raw HTML — thin pages give AI engines little to quote",
        "content.words.fail": "Only {words} words in raw HTML — the page is probably JS-rendered or near-empty; crawlers see almost nothing",
        "content.structure": "Structure: {h1}×H1, {h2}×H2, {questions} question-style headings (Q&A-shaped content is what AI answers quote)",
        # entity facts
        "facts.density.some": "Entity facts on page: {found} — fact-dense pages are what AI engines cite; vague marketing copy is ignored",
        "facts.density.none": "Entity facts on page: none found — fact-dense pages are what AI engines cite; vague marketing copy is ignored",
        # meta & language
        "meta.basics.some": "Meta & language: {found}",
        "meta.basics.none": "Meta & language: almost nothing set",
        # page and run level
        "page.dead": "Page listed in the sitemap returns HTTP {status} — a dead URL in your sitemap actively misleads crawlers; remove or fix it",
        "audit.site_fail": "Could not fetch the site: {error}",
        "audit.page_fail": "Could not fetch page: {error}",
        "sitemap.none": "No sitemap could be fetched — audited the homepage only. Add a sitemap.xml to enable full-site audits.",
        "cli.report_written": "Report written to {path} — score {score}/100 ({band})",
    },
    "ar": {
        # robots.txt
        "robots.exists.fail": "تعذّر جلب ملف robots.txt",
        "robots.exists.warn": "أعاد robots.txt رمز HTTP {status} — تعتبر الزواحف الملف الغائب إذنًا بالسماح للجميع، لكن القواعد الصريحة أكثر أمانًا",
        "robots.exists.pass": "ملف robots.txt موجود",
        "robots.ai_bots.fail": "يمنع robots.txt زواحف الذكاء الاصطناعي التالية: {bots}",
        "robots.ai_bots.pass_many": "لا يوجد أي زاحف ذكاء اصطناعي محظور؛ عدد البوتات المذكورة بالاسم: {count} ({bots}…) — أفضل ممارسة",
        "robots.ai_bots.pass_some": "لا يوجد أي زاحف محظور؛ عدد البوتات المذكورة بالاسم: {count}. تسمية أهم البوتات بالاسم تحميك إذا تغيّرت قاعدة * العامة لاحقًا",
        "robots.ai_bots.warn_none": "لا يوجد زاحف محظور، لكن لم يُذكر أي بوت بالاسم — الوصول يعتمد على قاعدة * وحدها",
        "robots.ai_bots.warn_partial": "يمنع robots.txt زواحف الذكاء الاصطناعي من الجذر / ويسمح فقط بـ {paths} — أي أن معظم الموقع مغلق أمام {bots}",
        # live bot access
        "bots.live_access.pass": "الصفحة الرئيسية تُقدَّم فعليًا (HTTP 200 ومحتوى حقيقي) إلى GPTBot وClaudeBot وPerplexityBot وGooglebot",
        "bots.live_access.fail": "الصفحة الرئيسية غير مقدَّمة لأي بوت من البوتات المفحوصة (حظر أو صفحة تحقق) — محركات الذكاء الاصطناعي لا تستطيع قراءة الموقع إطلاقًا",
        "bots.live_access.warn": "الصفحة الرئيسية غير مقدَّمة كما يجب إلى: {bots}",
        "bots.live_access.skipped": "تم تخطي الاختبار الحيّ لوصول البوتات (--no-live-bots)؛ احتُسبت درجة محايدة",
        # llms.txt
        "llms.exists.fail": "ملف /llms.txt غائب أو غير مقدَّم (HTTP {status}) — هذا الملف هو الخريطة التي تقرأها محركات الذكاء الاصطناعي أولًا",
        "llms.exists.fail_html": "يعيد /llms.txt صفحة HTML (بديل تطبيق أحادي الصفحة) وليس ملف llms.txt حقيقيًا",
        "llms.exists.pass": "ملف /llms.txt موجود ويُقدَّم كنص",
        "llms.quality": "جودة llms.txt — الكلمات: {words}، الروابط: {links}، الأقسام: {sections}",
        "llms.quality_missing": " — ينقصه: {notes}",
        "llms.full": "ملف /llms-full.txt موجود أيضًا (إضافة غير محتسبة في الدرجة)",
        # structured data
        "schema.present.fail": "لا توجد بيانات منظمة JSON-LD — لا تحصل محركات الذكاء الاصطناعي على حقائق مقروءة آليًا عن النشاط",
        "schema.present.pass": "بيانات JSON-LD موجودة — عدد الكتل: {count}، الأنواع: {types}",
        "schema.entity.pass": "سكيما الكيان ({types}) موجودة مع حقائق العنوان والتواصل وsameAs",
        "schema.entity.warn": "سكيما الكيان ({types}) موجودة لكنها هزيلة — أضف العنوان والهاتف وروابط الحسابات (sameAs)",
        "schema.entity.fail": "لا توجد سكيما Organization أو LocalBusiness — وهي أنفع كتلة لإجابات الذكاء الاصطناعي عن نشاط تجاري",
        "schema.coverage.some": "سكيما مساندة: {extras}",
        "schema.coverage.none": "سكيما مساندة: لا شيء من WebSite أو WebPage أو FAQPage",
        # freshness
        "freshness.fail": "لا توجد أي إشارة حداثة (لا dateModified في السكيما، ولا <time>، ولا Last-Modified) — محركات الذكاء الاصطناعي تستهين بالمحتوى الذي لا تستطيع تأريخه",
        "freshness.future": "تاريخ الحداثة {date} في المستقبل — التاريخ المزوّر أو الخاطئ يهدم الثقة؛ استخدم تاريخ آخر تعديل الحقيقي",
        "freshness.pass": "إشارة الحداثة موجودة، وآخر تحديث {date} ({age})",
        "freshness.old": "إشارة الحداثة قديمة: {date} ({age}) — حدّث المحتوى وdateModified معًا",
        "freshness.very_old": "إشارة الحداثة قديمة جدًا: {date} ({age})",
        # content legibility
        "content.words.pass": "عدد الكلمات المقروءة في HTML الخام: {words:,} — المحتوى لا يعتمد على جافاسكريبت في وجوده",
        "content.words.warn": "عدد الكلمات في HTML الخام: {words} فقط — الصفحات الهزيلة تعطي محركات الذكاء الاصطناعي القليل لتقتبسه",
        "content.words.fail": "عدد الكلمات في HTML الخام: {words} فقط — الصفحة على الأرجح تُبنى بجافاسكريبت أو شبه فارغة؛ الزواحف لا تكاد ترى شيئًا",
        "content.structure": "البنية — H1: {h1}، H2: {h2}، عناوين بصيغة سؤال: {questions} (المحتوى بصيغة سؤال وجواب هو ما تقتبسه إجابات الذكاء الاصطناعي)",
        # entity facts
        "facts.density.some": "حقائق الكيان في الصفحة: {found} — الصفحات الغنية بالحقائق هي ما تستشهد به محركات الذكاء الاصطناعي؛ العبارات التسويقية الغامضة تُتجاهل",
        "facts.density.none": "حقائق الكيان في الصفحة: لا شيء — الصفحات الغنية بالحقائق هي ما تستشهد به محركات الذكاء الاصطناعي؛ العبارات التسويقية الغامضة تُتجاهل",
        # meta & language
        "meta.basics.some": "الميتا واللغة: {found}",
        "meta.basics.none": "الميتا واللغة: لا شيء تقريبًا",
        # page and run level
        "page.dead": "صفحة مدرجة في ملف sitemap تعيد HTTP {status} — رابط ميت في ملف sitemap يضلّل الزواحف فعليًا؛ احذفه أو أصلحه",
        "audit.site_fail": "تعذّر جلب الموقع: {error}",
        "audit.page_fail": "تعذّر جلب الصفحة: {error}",
        "sitemap.none": "تعذّر جلب أي ملف sitemap — تم فحص الصفحة الرئيسية فقط. أضف sitemap.xml لتفعيل فحص الموقع بالكامل.",
        "cli.report_written": "تم كتابة التقرير في {path} — الدرجة {score}/100 ({band})",
    },
}


def t(lang: str, key: str, **kwargs) -> str:
    """Format message `key` in `lang`, falling back to English."""
    catalog = MESSAGES.get(lang) or MESSAGES["en"]
    template = catalog.get(key)
    if template is None:
        template = MESSAGES["en"].get(key)
    if template is None:
        return key
    return template.format(**kwargs)


def fragment(lang: str, token) -> str:
    """Translate one fragment token.

    `token` is either a display string ("phone", "lang=ar") or a
    (key, argument) tuple for a template ("few_links", 3).
    """
    catalog = FRAGMENTS.get(lang) or FRAGMENTS["en"]
    if isinstance(token, tuple):
        name, arg = token
        arg = "" if arg is None else arg
    elif token.startswith("lang="):
        name, arg = "lang_value", token[5:]
    else:
        name, arg = token, ""
    template = catalog.get(name)
    if template is None:
        template = FRAGMENTS["en"].get(name, name)
    return template.format(arg=arg) if "{" in template else template


def join(lang: str, items: list, sep: str = "comma") -> str:
    """Join already-translated items with the language's separator."""
    return (JOINERS.get(lang) or JOINERS["en"]).get(sep, ", ").join(items)


def fragments(lang: str, tokens: list, sep: str = "comma") -> str:
    """Translate and join fragment tokens with the language's separator."""
    return join(lang, [fragment(lang, token) for token in tokens], sep)


def age_phrase(lang: str, days: int) -> str:
    """How long ago something was updated: "1 day ago", "منذ يومين"."""
    if lang == "ar":
        if days == 1:
            return "منذ يوم واحد"
        if days == 2:
            return "منذ يومين"
        if 3 <= days <= 10:
            return f"منذ {days} أيام"
        return f"منذ {days} يومًا"
    return f"{days} day ago" if days == 1 else f"{days} days ago"


def pages_phrase(lang: str, count: int) -> str:
    """How many pages were audited: "1 page audited", "6 صفحات تم فحصها"."""
    if lang == "ar":
        if count == 1:
            return "صفحة واحدة تم فحصها"
        if count == 2:
            return "صفحتان تم فحصهما"
        if 3 <= count <= 10:
            return f"{count} صفحات تم فحصها"
        return f"{count} صفحة تم فحصها"
    return f"{count} page audited" if count == 1 else f"{count} pages audited"


def band_name(lang: str, key: str) -> str:
    """Translate a score band key (native, legible, competitive, partial, invisible)."""
    return (BANDS.get(lang) or BANDS["en"]).get(key, BANDS["en"][key])
