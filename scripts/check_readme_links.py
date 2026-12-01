#!/usr/bin/env python3
"""Check that local links in public Markdown files point to existing files.

Checks Markdown links `[text](path)` and backticked repository paths such as
`docs/research/` in README.md. External URLs and `#anchors` are skipped.
A link into `docs/man/` is an error: those drafts are not published (AGENTS/task 65).
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MD_LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
CODE_PATH = re.compile(r"`([A-Za-z0-9_.\-]+(?:/[A-Za-z0-9_.\-*]*)+)`")
REPO_TOP = ("app/", "data/", "docs/", "scripts/", "tests/", "backend/", "supabase/", "content/", "english/")
PRIVATE_PREFIX = "docs/man"


def _is_external(target: str) -> bool:
    return bool(re.match(r"^[a-zA-Z][a-zA-Z0-9+.\-]*:", target)) or target.startswith("//")


def check_file(md: Path, root: Path = ROOT) -> list[str]:
    """Return human-readable problems for one Markdown file."""
    problems: list[str] = []
    text = md.read_text(encoding="utf-8")
    base = md.parent
    for lineno, line in enumerate(text.splitlines(), 1):
        targets = [(m.group(1), "link") for m in MD_LINK.finditer(line)]
        targets += [(m.group(1), "path") for m in CODE_PATH.finditer(line) if m.group(1).startswith(REPO_TOP)]
        for raw, kind in targets:
            if _is_external(raw) or raw.startswith("#"):
                continue
            target = raw.split("#", 1)[0]
            if not target:
                continue
            # Markdown links are relative to the file; backticked repo paths are written from the project root.
            rel = ((base if kind == "link" else root) / target).resolve()
            try:
                posix = rel.relative_to(root.resolve()).as_posix()
            except ValueError:
                problems.append(f"{md.name}:{lineno}: {raw} — веде за межі проєкту")
                continue
            if posix == PRIVATE_PREFIX or posix.startswith(PRIVATE_PREFIX + "/"):
                problems.append(f"{md.name}:{lineno}: {raw} — docs/man не публікується")
                continue
            if "*" in target:
                if not any(root.glob(posix)):
                    problems.append(f"{md.name}:{lineno}: {raw} — шаблон нічого не знаходить")
                continue
            if not rel.exists():
                problems.append(f"{md.name}:{lineno}: {raw} ({kind}) — файл не існує")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="*", type=Path, default=[ROOT / "README.md"])
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # Windows console: Cyrillic messages stay readable
    problems = [p for f in args.files for p in check_file(f)]
    for p in problems:
        print(p)
    print(f"links: {len(problems)} problem(s) in {len(args.files)} file(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
