#!/usr/bin/env python3
"""Prepare a GitHub Pages artifact without publishing it."""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
MARKER = ".axon-pages-build"
TEXT_ASSETS = {".html", ".js", ".css", ".json", ".webmanifest", ".svg"}


def verify_pages(destination: Path) -> None:
    """Reject local-only references, leaked keys, or source-only folders."""
    if not (destination / "index.html").is_file() or not (destination / "404.html").is_file():
        raise ValueError("Pages-збірка не має кореневих сторінок index.html / 404.html.")
    app = destination / "app"
    if not (app / "index.html").is_file() or not (app / "sw.js").is_file():
        raise ValueError("Pages-збірка не містить PWA в app/.")
    forbidden_parts = {"docs", "tests", "sources", "backend", ".git"}
    for path in destination.rglob("*"):
        if not path.is_file():
            continue
        relative_parts = {part.lower() for part in path.relative_to(destination).parts}
        if relative_parts & forbidden_parts:
            raise ValueError(f"До Pages потрапила службова папка: {path.relative_to(destination)}")
        if path.suffix.lower() in TEXT_ASSETS:
            text = path.read_text(encoding="utf-8", errors="replace").lower()
            if "localhost" in text or "127.0.0.1" in text:
                raise ValueError(f"У Pages лишилося посилання на локальний сервер: {path.relative_to(destination)}")
            if "sk-ant-api03-" in text or "sk-proj-" in text:
                raise ValueError(f"У Pages виявлено схожий на секрет ключ: {path.relative_to(destination)}")
    # Since task 66 app.js is split into app_*.js modules; the registration lives in app_init.js.
    app_source = "\n".join(path.read_text(encoding="utf-8") for path in sorted(app.glob("app*.js")))
    if "serviceWorker.register('sw.js'" not in app_source:
        raise ValueError("Service worker має реєструватися відносно /app/.")
    manifest = json.loads((app / "manifest.webmanifest").read_text(encoding="utf-8"))
    if manifest.get("scope") != "./" or manifest.get("start_url") != "./":
        raise ValueError("PWA start_url/scope мають лишатися відносними для Pages-підпапки.")


def build_pages(out: Path) -> None:
    from scripts.build_static import build as build_static

    destination = out.expanduser().resolve()
    if destination == ROOT or destination in ROOT.parents:
        raise ValueError("Каталог GitHub Pages не може бути коренем проєкту.")
    if destination.exists():
        if (destination / MARKER).exists():
            shutil.rmtree(destination)
        elif any(destination.iterdir()):
            raise ValueError(f"Каталог не порожній і не є збіркою AXON Pages: {destination}")
    destination.mkdir(parents=True, exist_ok=True)
    app_out = destination / "app"
    build_static(app_out)
    (destination / ".nojekyll").write_text("", encoding="utf-8")
    (destination / "index.html").write_text(
        '<!doctype html><meta charset="utf-8"><meta name="robots" content="noindex">'
        '<title>AXON</title><p>Відкриваємо AXON…</p>'
        '<script>location.replace("app/")</script>'
        '<noscript><a href="app/">Відкрити AXON</a></noscript>\n', encoding="utf-8")
    (destination / "404.html").write_text(
        '<!doctype html><meta charset="utf-8"><meta http-equiv="refresh" content="0;url=app/">'
        '<title>AXON</title><a href="app/">Відкрити AXON</a>\n', encoding="utf-8")
    verify_pages(destination)
    manifest = {
        "format": "axon-github-pages-v1",
        "artifact": "dist/pages",
        "app_root": "app/",
        "relative_paths": True,
        "published": False,
        "sha256": {},
    }
    for path in sorted(destination.rglob("*")):
        if path.is_file() and path.name not in {"BUILD_STATUS.json", "PAGES_BUILD.json"}:
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            manifest["sha256"][str(path.relative_to(destination)).replace("\\", "/")] = digest
    (destination / "PAGES_BUILD.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (destination / MARKER).write_text("axon-pages-build-v1\n", encoding="utf-8")
    print(f"Pages-збірку створено: {destination} (без публікації)")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "dist/pages")
    args = parser.parse_args()
    build_pages(args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
