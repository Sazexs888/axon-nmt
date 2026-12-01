#!/usr/bin/env python3
"""Generate the service worker's precache file list and content version."""
from __future__ import annotations

import argparse
import hashlib
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SW_PATH = ROOT / 'app/sw.js'
START = '// BEGIN GENERATED PRECACHE'
END = '// END GENERATED PRECACHE'


def precache_paths() -> list[str]:
    # Licences and notes are kept in the repository but are not needed offline.
    runtime = lambda path: path.is_file() and path.suffix.lower() not in {'.md', '.txt'} and path.name != 'LICENSE'
    app_files = sorted(path for path in (ROOT / 'app').rglob('*') if runtime(path))
    paths = ['./'] + [f'./{path.relative_to(ROOT / "app").as_posix()}' for path in app_files]
    data_files = [ROOT / 'data/seed_content.json', ROOT / 'data/english/vocab_1000.json', ROOT / 'data/generated/math_items.json']
    data_files.extend(sorted((ROOT / 'data/course').rglob('*')))
    data_files.extend(sorted((ROOT / 'data/reference').glob('*.json')))
    for subject in ('math', 'ukrainian', 'history', 'english'):
        data_files.extend(sorted((ROOT / 'data/official' / subject).glob('*.json')))
    paths.extend(f'../data/{path.relative_to(ROOT / "data").as_posix()}' for path in data_files if path.is_file())
    return list(dict.fromkeys(paths))


def render(source: str) -> str:
    paths = precache_paths()
    digest = hashlib.sha256()
    # Hash every precached asset plus the service-worker logic with this block
    # replaced by a stable marker, avoiding a version/hash self-reference.
    if START in source and END in source:
        normalized = re.sub(r'(?s)// BEGIN GENERATED PRECACHE.*?// END GENERATED PRECACHE', f'{START}\n{END}', source)
    else:
        normalized = re.sub(r'(?ms)^const VERSION = .*?^const FILES = \[.*?;\n', f'{START}\n{END}\n', source, count=1)
    digest.update(normalized.encode('utf-8'))
    for url in paths:
        relative = url[2:] if url.startswith('./') else url[8:]
        file_path = ROOT / ('app' if url.startswith('./') else 'data') / relative
        if url == './':
            file_path = ROOT / 'app/index.html'
        payload = normalized.encode('utf-8') if file_path == SW_PATH else file_path.read_bytes()
        digest.update(url.encode('utf-8') + b'\0' + payload)
    version = 'h' + digest.hexdigest()[:12]
    rows = ', '.join("'" + path.replace('\\', '\\\\').replace("'", "\\'") + "'" for path in paths)
    block = f"{START}\nconst VERSION = '{version}';\nconst CACHE = `${{PREFIX}}app-${{VERSION}}`;\nconst FILES = [{rows}];\n{END}"
    if START in source and END in source:
        return re.sub(r'(?s)// BEGIN GENERATED PRECACHE.*?// END GENERATED PRECACHE', block, source)
    pattern = r"(?ms)^const VERSION = .*?^const FILES = \[.*?;\n"
    updated, count = re.subn(pattern, block, source, count=1, flags=re.S)
    if count != 1:
        raise ValueError('Не знайдено рівно одного блоку VERSION/FILES у app/sw.js')
    return updated


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='fail if the checked-in manifest is stale')
    args = parser.parse_args()
    source = SW_PATH.read_text(encoding='utf-8')
    expected = render(source)
    if args.check:
        if source != expected:
            print('Service-worker precache manifest застарів; запусти python3 scripts/build_sw_manifest.py')
            return 1
        print(f'Service-worker precache OK ({len(precache_paths())} файлів)')
        return 0
    SW_PATH.write_text(expected, encoding='utf-8')
    print(f'Service-worker precache оновлено ({len(precache_paths())} файлів)')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
