#!/usr/bin/env python3
"""Build a learner-facing index of course drafts that pass structural checks."""
import json
import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COURSE = ROOT / 'data/course'
SUBJECTS = ('math', 'ukrainian', 'history', 'english')

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    index = {}
    for subject in SUBJECTS:
        ready = []
        for path in sorted((COURSE / subject).glob('*.json')):
            if path.name == 'syllabus.json':
                continue
            try:
                lesson = json.loads(path.read_text(encoding='utf-8'))
            except (OSError, json.JSONDecodeError):
                continue
            words = sum(len(section.get('text', '').split()) for section in lesson.get('theory', []))
            # «superseded»: the topic is covered by a better lesson (e.g. a reviewed NMT-topic lesson).
            if lesson.get('lesson_quality_status') not in ('outline_incomplete', 'superseded') and ((words >= 1500) or (lesson.get('course_quality') in ('topic_draft', 'claude_rewritten', 'claude_written', 'gemini_draft') and words >= 100 and len(lesson.get('theory', [])) >= 6 and len(lesson.get('worked_examples', [])) >= 3 and len(lesson.get('mini_test', [])) >= 5)):
                ready.append(lesson['id'])
        index[subject] = ready
    target = COURSE / 'index.json'
    rendered = json.dumps(index, ensure_ascii=False, indent=2) + '\n'
    if args.check:
        if not target.is_file() or target.read_text(encoding='utf-8') != rendered:
            print('Course index застарів; запусти python3 scripts/build_course_index.py')
            return 1
        print('Course index OK')
        return 0
    target.write_text(rendered, encoding='utf-8')
    print('Course index:', ', '.join(f'{key}={len(value)}' for key, value in index.items()))
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
