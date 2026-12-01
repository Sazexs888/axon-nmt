#!/usr/bin/env python3
"""Build the self-contained static PWA for deployment under an arbitrary URL prefix."""
from __future__ import annotations
import argparse
import hashlib
import json
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MARKER = '.vektor-static-build'


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def pilot_freeze() -> dict | None:
    path = ROOT / 'data/pilot/freeze_manifest.json'
    if not path.exists():
        return None
    manifest = json.loads(path.read_text(encoding='utf-8'))
    if manifest.get('format') != 'vektor-pilot-freeze-v1':
        raise ValueError('Невідомий формат маніфесту замороження.')
    for relative, expected in manifest.get('files', {}).items():
        file_path = ROOT / relative
        if not file_path.is_file() or sha256(file_path) != expected:
            raise ValueError(f'Пілотне замороження застаріло: {relative} змінено. Після рецензії повторно імпортуй її та заморозь версію.')
    return manifest


def seed_for_build(seed: dict, frozen: dict | None) -> dict:
    """Apply the declared pilot scope to the copied content, never the source file."""
    if frozen and set(frozen.get('pilot_scope', [])) == {'math'}:
        seed = dict(seed)
        seed['subjects'] = [dict(subject) for subject in seed.get('subjects', []) if subject.get('id') == 'math']
        math = seed['subjects'][0]
        math['topics'] = [topic for topic in math.get('topics', []) if topic.get('pilot_scope') is not False]
        topic_ids = {topic['id'] for topic in math['topics']}
        math['questions'] = [question for question in math.get('questions', []) if question.get('topic') in topic_ids]
        seed['math_skills'] = [skill for skill in seed.get('math_skills', []) if skill.get('topic') in topic_ids]
        seed['math_question_skill_overrides'] = {qid: skills for qid, skills in seed.get('math_question_skill_overrides', {}).items()
                                                if any(question['id'] == qid for question in math['questions'])}
        seed['cards'] = [card for card in seed.get('cards', []) if card.get('subject') == 'math' and card.get('topic') in topic_ids]
        seed['task_guides'] = {key: value for key, value in seed.get('task_guides', {}).items() if key.startswith('math:')}
    return seed


def pilot_app_source(source: str, frozen: dict | None) -> str:
    if frozen and set(frozen.get('pilot_scope', [])) == {'math'}:
        needle = "const pilotRequested = new URLSearchParams(location.search).get('pilot') === '1';"
        if source.count(needle) != 1:
            raise ValueError('Не знайшов перемикач пілотного режиму для математичної збірки.')
        source = source.replace(needle, 'const pilotRequested = true;')
    return source


def build(out: Path) -> None:
    frozen = pilot_freeze()
    destination = out.expanduser().resolve()
    root = ROOT.resolve()
    original_destination = out.expanduser()
    if original_destination.is_symlink() or destination == root or destination in root.parents:
        raise ValueError('Не можна використовувати корінь проєкту або символічне посилання як каталог збірки.')
    if destination.exists() and any(destination.iterdir()):
        if not (destination / MARKER).is_file():
            raise ValueError(f'Каталог не порожній і не є попередньою збіркою Вектора: {destination}')
        allowed = {MARKER, 'data', 'PILOT_FREEZE.json', 'BUILD_STATUS.json', *(path.name for path in (ROOT / 'app').iterdir())}
        unexpected = {path.name for path in destination.iterdir()} - allowed
        if unexpected:
            raise ValueError(f'У каталозі збірки є сторонні файли, збережи їх окремо: {sorted(unexpected)}')
        shutil.rmtree(destination)
    destination.mkdir(parents=True, exist_ok=True)
    for path in (ROOT / 'app').iterdir():
        if path.is_file():
            shutil.copy2(path, destination / path.name)
        elif path.is_dir():
            shutil.copytree(path, destination / path.name)
    data_dir = destination / 'data'
    data_dir.mkdir()
    seed_path = ROOT / 'data' / 'seed_content.json'
    if frozen and set(frozen.get('pilot_scope', [])) == {'math'}:
        seed = seed_for_build(json.loads(seed_path.read_text(encoding='utf-8')), frozen)
        (data_dir / 'seed_content.json').write_text(json.dumps(seed, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    else:
        shutil.copy2(seed_path, data_dir / 'seed_content.json')
    # Copy every runtime data folder the client fetches (generated banks, cards, templates, course,
    # reference, official banks, vocabulary). Raw sources and authoring notes stay out of the build.
    runtime_ignore = shutil.ignore_patterns('*.md', '*.csv', '*.txt', '*.py', '__pycache__')
    for folder in ('generated', 'course', 'reference', 'english', 'official', 'templates'):
        if (ROOT / 'data' / folder).is_dir():
            shutil.copytree(ROOT / 'data' / folder, data_dir / folder, ignore=runtime_ignore)
    pilot_review = ROOT / 'data' / 'pilot' / 'math_skill_graph_review.json'
    if pilot_review.is_file():
        (data_dir / 'pilot').mkdir()
        shutil.copy2(pilot_review, data_dir / 'pilot' / pilot_review.name)
    if frozen:
        shutil.copy2(ROOT / 'data/pilot/freeze_manifest.json', destination / 'PILOT_FREEZE.json')
    else:
        (destination / 'BUILD_STATUS.json').write_text(json.dumps({
            'status': 'draft-not-for-pilot',
            'reason': 'Учительська перевірка ще не завершена; dist створено для локальної QA, не для учнів.',
        }, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    app_js = destination / 'app.js'
    source = app_js.read_text(encoding='utf-8')
    source = pilot_app_source(source, frozen)
    app_js.write_text(source, encoding='utf-8')
    loader_js = destination / 'content_loader.js'
    loader_source = loader_js.read_text(encoding='utf-8')
    replacements = {
        "'../data/seed_content.json'": "'./data/seed_content.json'",
        "'../data/generated/math_items.json'": "'./data/generated/math_items.json'",
        "'../data/official/math/index.json'": "'./data/official/math/index.json'",
        "'../data/official/ukrainian/index.json'": "'./data/official/ukrainian/index.json'",
        "'../data/official/history/index.json'": "'./data/official/history/index.json'",
        "'../data/official/english/index.json'": "'./data/official/english/index.json'",
    }
    for old, new_path in replacements.items():
        loader_source = loader_source.replace(old, new_path)
    loader_js.write_text(loader_source, encoding='utf-8')
    sw = destination / 'sw.js'
    sw_source = sw.read_text(encoding='utf-8')
    replaced = sw_source.count("'../data/seed_content.json'")
    sw_source = sw_source.replace("'../data/seed_content.json'", "'./data/seed_content.json'")
    if replaced != 1:
        raise ValueError('Не знайшов єдине очікуване посилання на контент у service worker.')
    generated_sw_path = "'../data/generated/math_items.json'"
    if sw_source.count(generated_sw_path) != 1:
        raise ValueError('Не знайшов єдине очікуване посилання на банк у service worker.')
    sw_source = sw_source.replace(generated_sw_path, "'./data/generated/math_items.json'")
    vocab_sw_path = "'../data/english/vocab_1000.json'"
    if sw_source.count(vocab_sw_path) != 1:
        raise ValueError('Не знайшов посилання на словник у service worker.')
    sw_source = sw_source.replace(vocab_sw_path, "'./data/english/vocab_1000.json'")
    official_sw_path = "'../data/official/math/index.json'"
    if sw_source.count(official_sw_path) != 1:
        raise ValueError('Не знайшов посилання на каталог офіційних банків у service worker.')
    sw_source = sw_source.replace(official_sw_path, "'./data/official/math/index.json'")
    sw_source = re.sub(r"'\.\./data/official/math/([^']+)'", r"'./data/official/math/\1'", sw_source)
    sw_source = re.sub(r"'\.\./data/official/(ukrainian|history|english)/([^']+)'", r"'./data/official/\1/\2'", sw_source)
    sw.write_text(sw_source, encoding='utf-8')
    for javascript in destination.rglob('*.js'):
        source = javascript.read_text(encoding='utf-8')
        rewritten = re.sub(r"(['\"`])\.\./data/", r"\1./data/", source)
        if rewritten != source:
            javascript.write_text(rewritten, encoding='utf-8')
    sw_source = sw.read_text(encoding='utf-8')
    match = re.search(r'const FILES = \[(.*?)\];', sw_source, re.S)
    if not match:
        raise ValueError('Не знайдено список precache у service worker статичної збірки.')
    precache = re.findall(r"'([^']+)'", match.group(1))
    missing = []
    for url in precache:
        if url == './':
            file_path = destination / 'index.html'
        elif url.startswith('./'):
            file_path = destination / url[2:]
        else:
            raise ValueError(f'Service worker має не локальний відносний шлях: {url}')
        if not file_path.is_file():
            missing.append(url)
    if missing:
        raise ValueError(f'Відсутні precache-файли у статичній збірці: {missing[:10]}')
    (destination / MARKER).write_text('vektor-static-build-v1\n', encoding='utf-8')
    manifest = json.loads((destination / 'manifest.webmanifest').read_text(encoding='utf-8'))
    manifest['start_url'] = './'
    manifest['scope'] = './'
    (destination / 'manifest.webmanifest').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    status = 'заморожена пілотна версія' if frozen else 'чернетка для локальної QA — не роздавати учням'
    print(f'Статичну збірку створено: {destination} (PWA scope ./; {status})')


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=ROOT / 'dist')
    args = parser.parse_args()
    build(args.out)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
