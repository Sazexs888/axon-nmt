#!/usr/bin/env python3
"""Paired comparison for hypothesis H2 of docs/research/real-assistments/PROTOCOL.md:
per-skill (shrunk) EM parameters vs one global EM parameter set, on the same held-out answers.

    py scripts/research_real_assistments_h2.py --data tmp/external/assistments2009/skill_builder_corrected.csv \
        --results docs/research/real-assistments/results_r1.json

compare_fitted_bkt reports paired differences only against the hand-set parameters, so this script replays the
held-out predictions with the parameters it already fitted (stored in results_r1.json) — same students, same
chronological split, same update rule — and bootstraps the per-student difference. Nothing is refitted.
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from backend.app.recommenders import bkt_update  # noqa: E402
from scripts.evaluate_recommenders import predict_bkt, split_bkt_rows  # noqa: E402
import research_real_assistments as study  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--iterations", type=int, default=1000)
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    saved = json.loads(args.results.read_text(encoding="utf-8"))
    r1 = saved["r1"]
    by_user = study.load(args.data)
    eligible = sorted(user for user, events in by_user.items() if len(events) >= 20)
    chosen = sorted(random.Random(saved["seed"]).sample(eligible, min(r1["data"]["students_used"], len(eligible))))
    rows = [{"id": f"{user}-{i:05d}", "participant_id": user, "subject": "math", "topic": skill, "skills": [skill],
             "correct": bool(correct), "mode": "learn", "timestamp": order}
            for user in chosen for i, (order, skill, correct) in enumerate(by_user[user])]
    if len(rows) != r1["data"]["answers_used"]:
        raise SystemExit("Вибірка не збігається з results_r1.json — перевір seed і дані")
    _, test_ids = split_bkt_rows(rows, r1["training_fraction"])
    hierarchy = r1["hierarchical_fit"]
    em_global = hierarchy["global"]["parameters"]
    em_skill = {key.split("|", 1)[1]: row["parameters"] for key, row in hierarchy["skills"].items() if "parameters" in row}

    per_user: dict[str, dict[str, list[float]]] = defaultdict(lambda: {"global": [], "skill": []})
    states: dict[str, dict[str, dict[str, float]]] = defaultdict(lambda: {"global": {}, "skill": {}})
    for row in sorted(rows, key=lambda r: (r["participant_id"], r["timestamp"], r["id"])):
        user, skill, correct = row["participant_id"], row["topic"], row["correct"]
        for name, params in (("global", em_global), ("skill", em_skill.get(skill, em_global))):
            prior = states[user][name].get(skill, params["p_init"])
            if (user, row["id"]) in test_ids:
                per_user[user][name].append((predict_bkt(prior, params) - int(correct)) ** 2)
            states[user][name][skill] = bkt_update(prior, correct, params)

    users = [u for u, v in per_user.items() if v["global"]]
    total = lambda sample, name: sum(sum(per_user[u][name]) for u in sample) / sum(len(per_user[u][name]) for u in sample)
    point = total(users, "skill") - total(users, "global")
    rng = random.Random(20261127)
    boots = sorted(total(s, "skill") - total(s, "global")
                   for s in ([rng.choice(users) for _ in users] for _ in range(args.iterations)))
    out = {"hypothesis": "H2: per-skill shrunk EM vs one global EM set (Brier, paired by student)",
           "students": len(users), "test_answers": sum(len(per_user[u]["global"]) for u in users),
           "brier_global": total(users, "global"), "brier_skill": total(users, "skill"),
           "brier_skill_minus_global": point,
           "ci95": {"low": boots[int(0.025 * (len(boots) - 1))], "high": boots[int(0.975 * (len(boots) - 1))],
                    "iterations": args.iterations, "unit": "student paired bootstrap"}}
    saved["r1_h2"] = out
    args.results.write_text(json.dumps(saved, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
