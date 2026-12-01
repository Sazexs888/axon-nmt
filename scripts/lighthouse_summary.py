#!/usr/bin/env python3
"""Summarise Lighthouse JSON runs as a Markdown table (median of runs), before vs after.

    py scripts/lighthouse_summary.py docs/benchmarks/lighthouse-before docs/benchmarks/lighthouse-after

Files are named <target>-run<N>.json (target: pages = published site, local = 127.0.0.1).
Numbers come only from the JSON reports; nothing is typed by hand (task 65, stage 3).
"""
from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
from collections import defaultdict
from pathlib import Path

METRICS = [
    ("performance", "Performance, бал", lambda r: r["categories"]["performance"]["score"] * 100, 0),
    ("best-practices", "Best practices, бал", lambda r: r["categories"]["best-practices"]["score"] * 100, 0),
    ("fcp", "FCP, мс", lambda r: r["audits"]["first-contentful-paint"]["numericValue"], 0),
    ("lcp", "LCP, мс", lambda r: r["audits"]["largest-contentful-paint"]["numericValue"], 0),
    ("tbt", "TBT, мс", lambda r: r["audits"]["total-blocking-time"]["numericValue"], 0),
    ("si", "Speed Index, мс", lambda r: r["audits"]["speed-index"]["numericValue"], 0),
    ("bytes", "Передано, КБ", lambda r: r["audits"]["total-byte-weight"]["numericValue"] / 1024, 0),
    ("requests", "Запитів", lambda r: len(r["audits"]["network-requests"]["details"]["items"]), 0),
]


def load_runs(folder: Path) -> dict[str, list[dict]]:
    runs: dict[str, list[dict]] = defaultdict(list)
    for path in sorted(folder.glob("*-run*.json")):
        match = re.fullmatch(r"(.+)-run\d+\.json", path.name)
        report = json.loads(path.read_text(encoding="utf-8"))
        if match and not report.get("runtimeError"):
            runs[match.group(1)].append(report)
    return runs


def summarise(folder: Path) -> dict[str, dict[str, tuple[float, list[float]]]]:
    result = {}
    for target, reports in load_runs(folder).items():
        result[target] = {key: (statistics.median(values := [fn(r) for r in reports]), values)
                          for key, _, fn, _ in METRICS}
    return result


def table(before: dict, after: dict | None) -> str:
    lines = []
    for target in sorted(before):
        lines.append(f"\n**{target}** (прогонів: до {len(next(iter(before[target].values()))[1])}"
                     + (f", після {len(next(iter(after[target].values()))[1])}" if after and target in after else "") + ")\n")
        lines.append("| Метрика | До (медіана; прогони) | Після (медіана; прогони) | Зміна |")
        lines.append("|---|---:|---:|---:|")
        for key, label, _, _ in METRICS:
            b_med, b_vals = before[target][key]
            cell_b = f"{b_med:.0f}; " + " / ".join(f"{v:.0f}" for v in b_vals)
            if after and target in after:
                a_med, a_vals = after[target][key]
                cell_a = f"{a_med:.0f}; " + " / ".join(f"{v:.0f}" for v in a_vals)
                change = f"{(a_med - b_med) / b_med * 100:+.1f} %" if b_med else "—"
            else:
                cell_a, change = "—", "—"
            lines.append(f"| {label} | {cell_b} | {cell_a} | {change} |")
    return "\n".join(lines)


START_DATA = ("data/seed_content.json", "data/official/math/index.json", "app/app.js", "vendor/katex/katex.min.js", "app/styles.css")


def resources_table(folder: Path) -> str:
    """Transfer size and download time of the start-up data files, median over runs, per target."""
    lines = ["| Ціль | Файл | Передано, КБ | Розпаковано, КБ | Час завантаження, мс (медіана; прогони) |", "|---|---|---:|---:|---:|"]
    for target, reports in sorted(load_runs(folder).items()):
        for name in START_DATA:
            rows = [next((i for i in r["audits"]["network-requests"]["details"]["items"]
                          if i["url"].split("?")[0].endswith(name) and "networkEndTime" in i), None) for r in reports]
            rows = [row for row in rows if row]
            if not rows:
                continue
            times = [row["networkEndTime"] - row["networkRequestTime"] for row in rows]
            lines.append(f"| {target} | `{name}` | {statistics.median(row['transferSize'] for row in rows) / 1024:.1f} | "
                         f"{statistics.median(row['resourceSize'] for row in rows) / 1024:.1f} | "
                         f"{statistics.median(times):.0f}; " + " / ".join(f"{t:.0f}" for t in times) + " |")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path, nargs="?")
    parser.add_argument("--resources", action="store_true", help="print start-up data sizes and load times instead")
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if args.resources:
        print(resources_table(args.before))
        return 0
    before = summarise(args.before)
    after = summarise(args.after) if args.after and args.after.is_dir() else None
    print(table(before, after))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
