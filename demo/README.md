# Free web demo

A single static page — no signup, no backend, no secrets, no tracking.

- [`index.html`](index.html) — the whole demo (inline CSS/JS). Open it from
  disk, or host the `demo/` folder on any static host (e.g. GitHub Pages:
  Settings → Pages → deploy from branch, folder `/demo` if your host allows a
  subfolder, otherwise publish the repo root and link to `demo/`).
- [`sample-report.json`](sample-report.json) — bundled sample reports,
  transcribed from [`../examples/`](../examples/). The same JSON is embedded in
  `index.html` as a fallback so the sample still renders from `file://`.

## What the demo does — honestly

1. **Explains the tool** and its 7 check categories (100 points), in English
   and Arabic (RTL toggle; Arabic browsers start in Arabic).
2. **Generates the exact CLI command** for the URL you enter, with options for
   report language (`--lang ar`), format, whole-site mode (`--site`),
   competitor comparison (`--compare`) and a CI gate (`--fail-under`).
3. **Browser pre-check (partial, never scored):** your browser tries to fetch
   `/robots.txt`, `/llms.txt` and `/llms-full.txt` from the site you entered,
   directly (nothing passes through any server of ours — there isn't one).
   - Most sites send no CORS headers, so the browser often **cannot read**
     those files even when they exist. The demo labels that outcome
     “couldn't read it here = unknown”, never “missing”, and never scores it.
   - When a file *is* readable, the demo parses it: which common AI crawlers
     robots.txt names or fully blocks, and llms.txt word/link/section counts
     (including the “SPA fallback HTML instead of text” trap).
   - Browsers cannot set GPTBot/ClaudeBot user-agents, so the live
     bot-access test only exists in the CLI.
4. **Renders real sample reports** from the bundled JSON — snapshots from
   `examples/`, labelled as such, in the exact shape `--format json` emits.

The full audit always runs locally:

```bash
git clone https://github.com/pixelforgehq/ai-visibility-audit
cd ai-visibility-audit && pip install -e .
ai-visibility-audit https://your-site.com        # add --lang ar for Arabic
```

(PyPI release pending — clone-install is the supported path until it lands;
then `pip install ai-visibility-audit` / `uvx ai-visibility-audit …` will work.)
