#!/usr/bin/env python3
"""Independent recount of STUDY.md headlines from dataset.csv only.
No network, no shared code with run_study.py analysis. Exits 1 on mismatch
with the numbers printed in STUDY.md headline section."""
import csv
import re
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
rows = list(csv.DictReader((HERE / "dataset.csv").open()))
assert len(rows) == 200, f"expected 200 rows, got {len(rows)}"
assert len({r["domain"] for r in rows}) == 200, "duplicate domains"

def truthy(v): return str(v).strip().lower() == "true"
def bots(r, k): return [b for b in r[k].split(";") if b]

rk = [r for r in rows if truthy(r["robots_known"])]
lk = [r for r in rows if truthy(r["llms_known"])]
ok = [r for r in rows if r["status"] == "ok"]

def line(label, n, d):
    print(f"{label}: {100*n/d:.1f}% ({n}/{d})" if d else f"{label}: n/a")
    return f"{100*n/d:.1f}% ({n}/{d})" if d else None

expected = []
expected.append(line("block >=1 AI bot", sum(1 for r in rk if bots(r, "blocked_bots")), len(rk)))
for bot in ["GPTBot", "ClaudeBot", "PerplexityBot", "Google-Extended", "OAI-SearchBot"]:
    expected.append(line(f"block {bot}", sum(1 for r in rk if bot in bots(r, "blocked_bots")), len(rk)))
expected.append(line("no llms.txt", sum(1 for r in lk if not truthy(r["llms_present"])), len(lk)))
expected.append(line("no schema", sum(1 for r in ok if not truthy(r["has_schema"])), len(ok)))
expected.append(line("no FAQ schema", sum(1 for r in ok if not truthy(r["has_faq_schema"])), len(ok)))
scores = [float(r["score"]) for r in ok]
print(f"median score: {statistics.median(scores):.1f} (n={len(scores)})")
for region in ["EG", "UAE", "global"]:
    sub = [r for r in rows if r["region"] == region]
    sub_rk = [r for r in rk if r["region"] == region]
    sub_lk = [r for r in lk if r["region"] == region]
    sub_ok = [r for r in ok if r["region"] == region]
    print(f"{region}: attempted {len(sub)}, ok {len(sub_ok)}, robots-known {len(sub_rk)}, "
          f"llms-known {len(sub_lk)}, block>=1 "
          f"{sum(1 for r in sub_rk if bots(r,'blocked_bots'))}/{len(sub_rk)}, "
          f"no-llms {sum(1 for r in sub_lk if not truthy(r['llms_present']))}/{len(sub_lk)}")

study = (HERE.parent / "STUDY.md").read_text()  # STUDY.md lives at repo root, data in study/
missing = [e for e in expected if e and e not in study]
if missing:
    print("MISMATCH: not found verbatim in STUDY.md:", missing)
    sys.exit(1)
print("VERIFY OK: every headline above appears verbatim in STUDY.md")
