#!/usr/bin/env python3
"""Create deterministic pilot-shaped JSON files for analysis smoke tests."""
from __future__ import annotations
import argparse
import json
from datetime import datetime, timezone, timedelta
from pathlib import Path


def build(out: Path, participants: int = 5, attempts_per_participant: int = 24) -> None:
    out.mkdir(parents=True, exist_ok=True)
    base = datetime(2026, 11, 1, tzinfo=timezone.utc)
    for index in range(1, participants + 1):
        code = f"synthetic-{index:02d}"
        attempts = []
        for n in range(attempts_per_participant):
            stamp = base + timedelta(days=n // 12, minutes=index * 3 + n)
            attempts.append({
                "id": f"{code}-a{n+1}", "participantId": code,
                "subject_id": "math", "topic_id": "math.linear_equations",
                "question_id": f"fixture-{n % 4}", "response": n % 4,
                "correct": ((n + index) % 3) != 0, "mode": "learn",
                "timestamp_utc": stamp.isoformat().replace("+00:00", "Z"),
                "seconds": 20 + n, "content_version": "synthetic",
                "skills": ["math.skill.linear_transposition"],
            })
        payload = {
            "format": "vektor-pilot", "version": 1, "participantId": code,
            "exportedAt": base.isoformat().replace("+00:00", "Z"),
            "variant": "frequency" if index % 2 else "bkt_graph",
            "contentVersion": "synthetic", "bktVersion": "bkt-v0-assumed",
            "consentAt": base.isoformat().replace("+00:00", "Z"),
            "pilotStartedAt": base.isoformat().replace("+00:00", "Z"),
            "appVersion": "fixture", "attempts": attempts,
            "recommendationEvents": [{"id": f"{code}-r1", "participantId": code,
                                      "timestamp": int((base + timedelta(minutes=5)).timestamp() * 1000),
                                      "variant": payload_variant, "contentVersion": "synthetic",
                                      "action": "shown", "shownTopicIds": ["math.linear_equations"]}
                                     for payload_variant in ["frequency" if index % 2 else "bkt_graph"]],
        }
        (out / f"vektor-pilot-{code}.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("tests/fixtures/pilot_synthetic"))
    args = parser.parse_args()
    build(args.out)
    print(f"Створено синтетичні експорти: {args.out.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
