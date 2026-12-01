#!/usr/bin/env python3
"""Inventory mock-exam material without declaring draft content reviewed."""
from __future__ import annotations
import json
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs/research/mock_exam_inventory_60.json"

def read(path):
    try: return json.loads(path.read_text())
    except (OSError, json.JSONDecodeError): return {}

def main():
    subjects = defaultdict(list)
    for path in sorted((ROOT / "data/generated/gemini").rglob("*.json")):
        data = read(path)
        for q in data.get("questions", []) if isinstance(data, dict) else []:
            subject = q.get("subject")
            if subject: subjects[subject].append(q)
    mocks = {}
    for path in sorted((ROOT / "data/generated/gemini/mock").glob("*.json")):
        data = read(path)
        for row in data.get("variants", []):
            mocks[f"{row.get('subject')}-{row.get('variant')}"] = {
                "subject": row.get("subject"), "variant": row.get("variant"),
                "questions": len(row.get("items", [])), "time_minutes": row.get("time_minutes"),
                "status": row.get("status", "draft"),
            }
    report = {"generated_at": "2026-11-15", "status": "inventory_only", "subjects": {}, "mock_variants": list(mocks.values())}
    for subject in sorted(subjects):
        qs = subjects[subject]
        report["subjects"][subject] = {
            "question_count": len(qs),
            "difficulty": dict(sorted(Counter(str(q.get("difficulty", "missing")) for q in qs).items())),
            "topics": len({q.get("topic") for q in qs if q.get("topic")}),
            "draft_questions": sum(q.get("status", "draft") == "draft" for q in qs),
            "missing_answer": sum(not q.get("answer") and q.get("type") not in {"matching", "ordering"} for q in qs),
        }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(report, ensure_ascii=False, indent=2))

if __name__ == "__main__": main()
