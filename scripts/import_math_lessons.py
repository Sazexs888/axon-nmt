#!/usr/bin/env python3
"""Import Gemini math lessons (GEMINI_TASK_05) from a ZIP or folder into data/course/math.

Run on the laptop:  py scripts/import_math_lessons.py "C:\\path\\MATH_LESSONS.zip"
Checks each lesson before copying (schema, keys in range, wrong-option explanations, no template
leftovers, valid SVG); bad lessons are reported and skipped. Then rebuilds data/course/index.json
and runs scripts/check_course.py. Nothing is overwritten unless --force is given.
"""
import json, re, shutil, subprocess, sys, tempfile, zipfile
from pathlib import Path
import xml.etree.ElementTree as ET
ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / 'data/course/math'
SYLLABUS = {l['id'] for l in json.loads((DEST / 'syllabus.json').read_text(encoding='utf-8'))['lessons']}
LEFTOVER = re.compile(r'\$\{[a-z_]+\}|\$p=…')

def problems(lesson, svg_path):
    out = []
    lid = lesson.get('id')
    if lid not in SYLLABUS: out.append('id не з силабусу')
    words = sum(len(s.get('text', '').split()) for s in lesson.get('theory', []))
    if words < 150: out.append(f'теорія {words} слів (< 150)')
    if len(lesson.get('theory', [])) < 6: out.append('теорія має < 6 розділів (індекс курсу їх не покаже)')
    if lesson.get('course_quality') not in ('gemini_draft', 'claude_written', 'claude_rewritten', 'topic_draft'): out.append('course_quality не з дозволених')
    if len(lesson.get('worked_examples', [])) < 3: out.append('< 3 прикладів')
    if not 5 <= len(lesson.get('mini_test', [])) <= 8: out.append('міні-тест не 5–8')
    if not 5 <= len(lesson.get('summary', [])) <= 8: out.append('summary не 5–8')
    for q in lesson.get('mini_test', []):
        ch = q.get('choices', []); exp = q.get('explanation', {})
        if not isinstance(q.get('answer'), int) or not 0 <= q['answer'] < len(ch): out.append(f"{q.get('id')}: ключ поза варіантами")
        if len(exp.get('wrong_options', [])) != len(ch) - 1: out.append(f"{q.get('id')}: пояснення неправильних неповні")
        if len(exp.get('steps', [])) < 2: out.append(f"{q.get('id')}: < 2 кроків")
        if len(set(map(str, ch))) != len(ch): out.append(f"{q.get('id')}: однакові варіанти")
    if LEFTOVER.search(json.dumps(lesson, ensure_ascii=False)): out.append('непідставлений шаблон')
    try:
        root = ET.parse(svg_path).getroot()
        if root.tag != '{http://www.w3.org/2000/svg}svg' or root.attrib.get('role') != 'img': out.append('SVG без role="img"')
    except (ET.ParseError, OSError): out.append('SVG відсутній або битий')
    return out

def main():
    if len(sys.argv) < 2: sys.exit(__doc__)
    src = Path(sys.argv[1]); force = '--force' in sys.argv
    tmp = None
    if src.suffix.lower() == '.zip':
        tmp = tempfile.mkdtemp(); zipfile.ZipFile(src).extractall(tmp); src = Path(tmp)
    files = sorted(src.rglob('math.*.json'))
    ok = bad = skipped = 0
    for f in files:
        lesson = json.loads(f.read_text(encoding='utf-8'))
        lid = lesson.get('id', f.stem)
        svg = next(iter(src.rglob(f'{lid}.svg')), None)
        issues = problems(lesson, svg) if svg else problems(lesson, Path('/nonexistent'))
        if (DEST / f'{lid}.json').exists() and not force: print(f'SKIP {lid}: вже є (додай --force)'); skipped += 1; continue
        if issues: print(f'BAD  {lid}: ' + '; '.join(issues)); bad += 1; continue
        lesson.setdefault('visualization', {})['asset'] = f'/data/course/math/visuals/{lid}.svg'
        (DEST / f'{lid}.json').write_text(json.dumps(lesson, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        shutil.copy(svg, DEST / 'visuals' / f'{lid}.svg'); ok += 1; print(f'OK   {lid}')
    print(f'Імпортовано {ok}, відхилено {bad}, пропущено {skipped}')
    if ok:
        subprocess.run([sys.executable, str(ROOT / 'scripts/build_course_index.py')], check=False)
        subprocess.run([sys.executable, str(ROOT / 'scripts/check_course.py')], check=False)
        subprocess.run([sys.executable, str(ROOT / 'scripts/audit_course.py')], check=False)  # positions, quotes, repeats
        print('Далі: py scripts/build_sw_manifest.py і node --test tests/*.test.mjs')
    if tmp: shutil.rmtree(tmp, ignore_errors=True)

if __name__ == '__main__': main()
