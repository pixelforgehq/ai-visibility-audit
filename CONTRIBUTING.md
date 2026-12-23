# Contributing

Thanks for helping make the bilingual web more legible to AI engines.

## Ground rules

1. **Zero dependencies.** The standard library only — this is a feature, not a limitation. PRs adding a runtime dependency will be declined.
2. **Every check is a pure function** over fetched content (see `src/ai_visibility_audit/checks.py`), so it can be unit-tested without network access. New checks must ship with tests in `tests/`.
3. **No invented data.** A check may only score bytes the target server actually served.
4. **No dark patterns.** Checks must never reward faked signals (e.g. future `dateModified`). Flag them instead.

## Easy first contributions

- Add a crawler to `src/ai_visibility_audit/bots.py` — one line, plus a link to the vendor's official crawler documentation in your PR description.
- Translate a new language: the message catalogue in `src/ai_visibility_audit/messages.py`
  holds every user-facing check message and the score bands, and the label tables in
  `src/ai_visibility_audit/report.py` hold the section headings and column names.
- Add a fixture-based test for an edge case you hit in the wild.

## Development

```bash
git clone https://github.com/Moayadelganzory2657/ai-visibility-audit
cd ai-visibility-audit
python -m venv .venv && source .venv/bin/activate
pip install -e . pytest
python -m pytest -q
```

## Pull requests

- Keep the change focused; describe the real-world site behaviour that motivated it.
- Make sure `python -m pytest -q` passes on Python 3.10+.


## Suggesting a new check

When proposing a new check, please explain the signal it measures, why it matters for AI answer engines, and how it can be verified from the bytes the target server actually served. Include an example of a passing and a failing page where possible.
