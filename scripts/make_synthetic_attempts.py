#!/usr/bin/env python3
"""Generate clearly labeled synthetic learner attempts for evaluator QA only."""
from __future__ import annotations
import argparse
import csv
import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIELDS = ["participant_id", "subject_id", "topic_id", "question_id", "response", "correct", "score", "max_score", "seconds", "timestamp_utc", "mode", "content_version", "error_type_id"]


def generate(participants: int, days: int, seed: int, out: Path) -> None:
    if participants < 1 or days < 1:
        raise ValueError("participants і days мають бути додатними")
    content = json.loads((ROOT / "data/seed_content.json").read_text(encoding="utf-8"))
    rng = random.Random(seed)
    topics = [(s["id"], t) for s in content["subjects"] for t in s["topics"]]
    params = content["models"]["bkt"]
    out.parent.mkdir(parents=True, exist_ok=True)
    start = datetime(2026, 1, 1, 9, tzinfo=timezone.utc)
    with out.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        for participant_no in range(1, participants + 1):
            participant = f"synthetic-{participant_no:02d}"
            mastery = {topic["id"]: rng.random() < 0.55 for _, topic in topics}
            for day in range(days):
                for slot in range(3):
                    subject_id, topic = topics[(participant_no * 7 + day * 3 + slot) % len(topics)]
                    prerequisites = [required for required in topic.get("requires", []) if required in mastery]
                    prerequisite_gap = bool(prerequisites) and any(not mastery[item] for item in prerequisites)
                    p_correct = 1 - params["slip"] if mastery[topic["id"]] else params["guess"]
                    if prerequisite_gap:
                        p_correct *= 0.55
                    correct = rng.random() < p_correct
                    if correct and rng.random() < params["learn"]:
                        mastery[topic["id"]] = True
                    timestamp = start + timedelta(days=day, minutes=participant_no * 2 + slot * 12)
                    writer.writerow({
                        "participant_id": participant, "subject_id": subject_id, "topic_id": topic["id"],
                        "question_id": f"synthetic-{topic['id']}-{day}-{slot}", "response": "1" if correct else "0",
                        "correct": int(correct), "score": int(correct), "max_score": 1,
                        "seconds": rng.randint(15, 120), "timestamp_utc": timestamp.isoformat(timespec="milliseconds").replace("+00:00", "Z"),
                        "mode": "learn", "content_version": "synthetic",
                        "error_type_id": "" if correct else ("prerequisite_gap" if prerequisite_gap else "concept_error"),
                    })


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--participants", type=int, default=30)
    parser.add_argument("--days", type=int, default=14)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    generate(args.participants, args.days, args.seed, args.out)
    print(f"Синтетичні дані: {args.participants} учасників × {args.days} днів → {args.out}")
    print("Не є результатами пілоту; не включати до дослідження.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
