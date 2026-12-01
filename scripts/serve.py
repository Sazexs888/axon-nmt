#!/usr/bin/env python3
"""Local static server for the prototype: python3 scripts/serve.py [port]

Same as `python3 -m http.server`, but every response carries `Cache-Control: no-cache`,
so the browser revalidates files after each edit instead of silently mixing a new
index.html with an old app.js/model.js from its heuristic HTTP cache.
Serves the project root (the client reads ../data/seed_content.json) on 127.0.0.1 only.
"""
import functools
import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class NoCacheHandler(SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()


def main() -> None:
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8080
    handler = functools.partial(NoCacheHandler, directory=str(ROOT))
    with ThreadingHTTPServer(("127.0.0.1", port), handler) as server:
        print(f"Вектор: http://localhost:{port}/app/  (Ctrl+C — зупинити)")
        server.serve_forever()


if __name__ == "__main__":
    main()
