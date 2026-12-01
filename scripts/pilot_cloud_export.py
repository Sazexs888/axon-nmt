"""Download pilot data from Supabase into the files `analyze_pilot.py` already reads.

Run on the researcher's own computer (the service key must never be committed or sent anywhere):

    set SUPABASE_URL=https://xxxx.supabase.co          (PowerShell: $env:SUPABASE_URL="...")
    set SUPABASE_SERVICE_KEY=<service_role / secret key>
    py scripts/pilot_cloud_export.py --out-dir data/pilot/cloud --exclude-codes P29,P30
    py scripts/analyze_pilot.py --input-dir data/pilot/cloud --out-dir docs/research/pilot-real

Writes one `vektor-pilot-<CODE>.json` per participant (same format as the in-app export)
plus `sus/sus.csv` and `sus/sus_summary.md` for the usability questionnaire.

`--exclude-codes` drops test participants from every table before analysis. P29 was used for the
live end-to-end check (25.11.2026) and P30 holds the `selftest-anon-insert` row from the RLS check,
so the real analysis should run with `--exclude-codes P29,P30`. The default excludes nothing.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
import statistics
import urllib.request
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

TABLES = ("pilot_sessions", "pilot_attempts", "pilot_events", "pilot_surveys")
PAGE = 1000


def fetch_table(base: str, key: str, table: str, opener=urllib.request.urlopen) -> list[dict]:
    rows: list[dict] = []
    offset = 0
    while True:
        url = f"{base}/rest/v1/{table}?select=*&order=received_at.asc&limit={PAGE}&offset={offset}"
        request = urllib.request.Request(url, headers={"apikey": key, "Authorization": f"Bearer {key}"})
        with opener(request) as response:
            chunk = json.loads(response.read().decode("utf-8"))
        rows.extend(chunk)
        if len(chunk) < PAGE:
            return rows
        offset += PAGE


def parse_codes(text: str) -> frozenset[str]:
    """'P29, p30' -> {'P29', 'P30'}; empty -> empty set. Rejects anything that is not a pilot code."""
    codes = [part.strip().upper() for part in (text or "").split(",") if part.strip()]
    bad = [code for code in codes if not re.fullmatch(r"P\d{2}", code)]
    if bad:
        raise ValueError(f"not pilot codes: {', '.join(bad)}")
    return frozenset(codes)


def drop_codes(tables: dict[str, list[dict]], exclude: frozenset[str]) -> tuple[dict[str, list[dict]], dict[str, int]]:
    """Remove every row of the excluded participants; return kept tables and removed row counts per table."""
    kept, removed = {}, {}
    for table, rows in tables.items():
        kept[table] = [row for row in rows if row.get("participant_code") not in exclude]
        removed[table] = len(rows) - len(kept[table])
    return kept, removed


def build_exports(tables: dict[str, list[dict]], exported_at: str) -> dict[str, dict]:
    by_code: dict[str, dict] = defaultdict(lambda: {"sessions": [], "attempts": {}, "events": {}, "surveys": []})
    for row in tables.get("pilot_sessions", []):
        by_code[row["participant_code"]]["sessions"].append(row["payload"])
    for row in tables.get("pilot_attempts", []):
        by_code[row["participant_code"]]["attempts"][row["id"]] = row["payload"]
    for row in tables.get("pilot_events", []):
        by_code[row["participant_code"]]["events"][row["id"]] = row["payload"]
    for row in tables.get("pilot_surveys", []):
        by_code[row["participant_code"]]["surveys"].append(row["payload"])
    exports = {}
    for code, data in sorted(by_code.items()):
        session = sorted(data["sessions"], key=lambda s: s.get("consent_at") or "")[:1]
        first = session[0] if session else {}
        attempts = sorted(data["attempts"].values(), key=lambda a: a.get("timestamp_utc") or "")
        survey = sorted(data["surveys"], key=lambda s: s.get("at") or "")[-1:] or [None]
        exports[code] = {
            "format": "vektor-pilot", "version": 1, "participantId": code, "exportedAt": exported_at,
            "contentVersion": first.get("content_version", "unknown"), "bktVersion": first.get("bkt_version", "unknown"),
            "variant": first.get("variant", "unknown"), "consentAt": first.get("consent_at"), "pilotStartedAt": first.get("consent_at"),
            "appVersion": first.get("app_version", "unknown"), "source": "supabase",
            "attempts": attempts, "recommendationEvents": sorted(data["events"].values(), key=lambda e: e.get("timestamp") or 0),
            **({"sus": survey[0]} if survey[0] else {}),
        }
    return exports


def write_outputs(exports: dict[str, dict], out_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    sus_dir = out_dir / "sus"  # kept apart: analyze_pilot.py reads every CSV in out_dir as attempts
    sus_dir.mkdir(exist_ok=True)
    scores = []
    with (sus_dir / "sus.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["participant", "score", *[f"q{i}" for i in range(1, 11)], "at"])
        for code, payload in exports.items():
            if payload["attempts"]:
                (out_dir / f"vektor-pilot-{code}.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
            sus = payload.get("sus")
            if sus:
                scores.append(float(sus["score"]))
                writer.writerow([code, sus["score"], *sus["answers"], sus.get("at", "")])
    summary = {"participants": len(exports), "with_attempts": sum(1 for p in exports.values() if p["attempts"]),
               "attempts": sum(len(p["attempts"]) for p in exports.values()), "sus_n": len(scores),
               "sus_mean": round(statistics.mean(scores), 1) if scores else None,
               "sus_sd": round(statistics.stdev(scores), 1) if len(scores) > 1 else None}
    lines = ["# Анкета зручності SUS (пілот)", "",
             f"Учасників з анкетою: **{summary['sus_n']}**.",
             f"Середній бал SUS: **{summary['sus_mean']}**" + (f" (SD {summary['sus_sd']})." if summary["sus_sd"] is not None else "."),
             "", "Орієнтир інтерпретації: 68 — середній рівень зручності для вебзастосунків; вище — краще за середнє.",
             "Мала вибірка друзів автора не є репрезентативною; результат описовий."]
    (sus_dir / "sus_summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out-dir", type=Path, default=Path("data/pilot/cloud"))
    parser.add_argument("--exclude-codes", default="", help="comma-separated test codes to drop, e.g. P29,P30 (default: none)")
    args = parser.parse_args()
    try:
        exclude = parse_codes(args.exclude_codes)
    except ValueError as error:
        parser.error(str(error))
    base = os.environ.get("SUPABASE_URL", "").rstrip("/")
    key = os.environ.get("SUPABASE_SERVICE_KEY", "")
    if not base or not key:
        parser.error("Задай змінні середовища SUPABASE_URL і SUPABASE_SERVICE_KEY (ключ service_role тримай лише локально).")
    tables, removed = drop_codes({table: fetch_table(base, key, table) for table in TABLES}, exclude)
    exported_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    summary = write_outputs(build_exports(tables, exported_at), args.out_dir)
    summary["excluded_codes"] = sorted(exclude)
    summary["excluded_rows"] = removed
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
