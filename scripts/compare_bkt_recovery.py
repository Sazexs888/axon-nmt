#!/usr/bin/env python3
"""Compare the `recovery` block of two BKT results.json files exactly (task 65, stage 4).

    py scripts/compare_bkt_recovery.py docs/research/bkt-fit/results.json tmp/bktrun_check/results.json

Prints the SHA-256 of both files and of their canonical `recovery` blocks, then either
«recovery: збігається» or the first differing paths (exact float equality, no tolerance).
Exit code 0 only when the blocks are identical.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def canonical(value) -> bytes:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def differences(a, b, path: str = "recovery", limit: int = 20) -> list[str]:
    out: list[str] = []

    def walk(x, y, where):
        if len(out) >= limit:
            return
        if type(x) is not type(y):
            out.append(f"{where}: тип {type(x).__name__} ≠ {type(y).__name__}")
        elif isinstance(x, dict):
            for key in sorted(set(x) | set(y)):
                if key not in x or key not in y:
                    out.append(f"{where}.{key}: є лише в {'першому' if key in x else 'другому'} файлі")
                else:
                    walk(x[key], y[key], f"{where}.{key}")
        elif isinstance(x, list):
            if len(x) != len(y):
                out.append(f"{where}: довжина {len(x)} ≠ {len(y)}")
            for i, (p, q) in enumerate(zip(x, y)):
                walk(p, q, f"{where}[{i}]")
        elif x != y:
            out.append(f"{where}: {x!r} ≠ {y!r}")

    walk(a, b, path)
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("reference", type=Path)
    parser.add_argument("candidate", type=Path)
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ref = json.loads(args.reference.read_text(encoding="utf-8"))
    cand = json.loads(args.candidate.read_text(encoding="utf-8"))
    print(f"SHA-256 {args.reference.as_posix()}: {sha256_file(args.reference)}")
    print(f"SHA-256 {args.candidate.as_posix()}: {sha256_file(args.candidate)}")
    if "recovery" not in ref or "recovery" not in cand:
        print("recovery: блоку немає в одному з файлів")
        return 2
    print(f"SHA-256 recovery (канонічний JSON) еталон: {hashlib.sha256(canonical(ref['recovery'])).hexdigest()}")
    print(f"SHA-256 recovery (канонічний JSON) прогін: {hashlib.sha256(canonical(cand['recovery'])).hexdigest()}")
    diff = differences(ref["recovery"], cand["recovery"])
    if not diff:
        print("recovery: збігається повністю")
        return 0
    print(f"recovery: НЕ збігається, перші розбіжності ({len(diff)}):")
    for line in diff:
        print("  " + line)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
