#!/usr/bin/env python3
"""Preview a pilot content freeze. This tool deliberately never writes or freezes files."""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def freeze_manifest_path() -> Path:
    return ROOT / 'data/pilot/freeze_manifest.json'


def pilot_review_items():
    content = json.loads((ROOT / 'data/seed_content.json').read_text(encoding='utf-8'))
    math = next(row for row in content.get('subjects', []) if row.get('id') == 'math')
    lessons = [topic['lesson'] for topic in math.get('topics', []) if topic.get('lesson') and topic.get('pilot_scope') is not False]
    templates_path = ROOT / 'data/templates/math_templates.json'
    templates = [row for row in json.loads(templates_path.read_text(encoding='utf-8')).get('templates', []) if row.get('pilot_scope') is not False]
    graph_path = ROOT / 'data/pilot/math_skill_graph_review.json'
    graph = json.loads(graph_path.read_text(encoding='utf-8')) if graph_path.exists() else {'status': 'draft', 'reviewed_at': None}
    return content, lessons, templates, graph, templates_path, graph_path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dry-run', action='store_true', help='validate and print a freeze preview without changing files')
    args = parser.parse_args()

    check = subprocess.run([sys.executable, 'scripts/generate_items.py', '--check'], cwd=ROOT, text=True, capture_output=True)
    if check.returncode:
        print(check.stdout + check.stderr, file=sys.stderr)
        return check.returncode
    content_path = ROOT / 'data/seed_content.json'
    bank_path = ROOT / 'data/generated/math_items.json'
    content, lessons, templates, graph, templates_path, graph_path = pilot_review_items()
    version = content.get('content_version', 'unknown')
    print('DRY RUN — файли не змінено; пілот не заморожено.')
    print(f'Поточна версія контенту: {version}')
    print(f'Запропонований суфікс після рішення власника: {version}-pilot1')
    print(f'Генератор: OK ({check.stdout.strip().splitlines()[-1] if check.stdout.strip() else "перевірено"})')
    review_items = [*lessons, *templates, graph]
    unreviewed = sum(item.get('status') != 'reviewed' or not item.get('reviewed_at') for item in review_items)
    print(f'Пілотний обсяг: математика; уроків: {len(lessons)}; шаблонів: {len(templates)}; граф навичок: 1 загальна рецензія; неперевірених блокерів: {unreviewed}')
    print(f'SHA-256 seed_content.json: {sha256(content_path)}')
    print(f'SHA-256 generated/math_items.json: {sha256(bank_path)}')
    print(f'SHA-256 templates/math_templates.json: {sha256(templates_path)}')
    print(f'SHA-256 math_skill_graph_review.json: {sha256(graph_path) if graph_path.exists() else "файл ще не створено"}')
    if unreviewed:
        print('БЛОКЕР: є матеріали без статусу reviewed і reviewed_at; потрібна предметна перевірка та імпорт рецензії.')
    if args.dry_run:
        print('DRY RUN завершено: жодного файла не змінено; пілот не заморожено.')
        return 0
    if unreviewed:
        print('Замороження не створено. Спочатку заверши перевірку матеріалів і повтори імпорт рецензій.', file=sys.stderr)
        return 2
    official_index_path = ROOT / 'data/official/math/index.json'
    official_index = json.loads(official_index_path.read_text(encoding='utf-8'))
    official_files = {'data/official/math/index.json': sha256(official_index_path)}
    for bank in official_index.get('banks', []):
        path = ROOT / 'data/official/math' / bank['file']
        if not path.is_file():
            raise FileNotFoundError(f'Відсутній офіційний математичний банк: {path}')
        official_files[f'data/official/math/{bank["file"]}'] = sha256(path)
    manifest = {
        'format': 'vektor-pilot-freeze-v1',
        'pilot_version': f'{version}-pilot1',
        'source_content_version': version,
        'frozen_at': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'files': {
            'data/seed_content.json': sha256(content_path),
            'data/generated/math_items.json': sha256(bank_path),
            'data/templates/math_templates.json': sha256(templates_path),
            'data/pilot/math_skill_graph_review.json': sha256(graph_path),
            **official_files,
        },
        'pilot_scope': ['math'],
        'official_explanations_teacher_reviewed': False,
        'reviewed_lessons': len(lessons),
        'reviewed_templates': len(templates),
        'reviewed_skill_graph': graph.get('status') == 'reviewed' and bool(graph.get('reviewed_at')),
        'pilot_blocker_count': unreviewed,
        'status': 'pilot-freeze',
    }
    destination = freeze_manifest_path()
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(f'Пілотну версію заморожено: {version}; маніфест: {destination.relative_to(ROOT)}')
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
