#!/usr/bin/env python3
"""Validate course syllabus references and full lesson drafts."""
from __future__ import annotations
import argparse, json, sys, xml.etree.ElementTree as ET
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
COURSE=ROOT/'data/course'

def read(path):
    try: return json.loads(path.read_text(encoding='utf-8'))
    except (OSError,json.JSONDecodeError) as exc: raise ValueError(f'{path.relative_to(ROOT)}: {exc}')

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--allow-incomplete',action='store_true',help='report incomplete outline files without failing')
    args=parser.parse_args(); errors=[]; outlines=[]
    subjects={p.parent.name:read(p) for p in COURSE.glob('*/syllabus.json')}
    required={'math','english','ukrainian','history'}
    if set(subjects)!=required: errors.append(f'missing syllabus: expected {sorted(required)}, found {sorted(subjects)}')
    for subject, syllabus in subjects.items():
        ids={item['id'] for item in syllabus.get('lessons',[])}
        if len(ids)!=len(syllabus.get('lessons',[])): errors.append(f'{subject}: duplicate lesson id')
        refs=syllabus.get('program_refs',{})
        for lesson in syllabus.get('lessons',[]):
            if not lesson.get('goal') or not lesson.get('program_refs'): errors.append(f"{subject}: incomplete metadata {lesson.get('id')}")
            for ref in lesson.get('program_refs',[]):
                if ref not in refs: errors.append(f"{subject}: unknown program ref {ref}")
            for prereq in lesson.get('prerequisites',[]):
                if prereq not in ids: errors.append(f"{subject}: unknown prerequisite {prereq}")
        for module in syllabus.get('modules',[]):
            if not set(module.get('lessons',[]))<=ids: errors.append(f"{subject}: module {module.get('id')} refers to missing lessons")
    math_syllabus=subjects.get('math',{})
    math_ids={item['id'] for item in math_syllabus.get('lessons',[])}
    math_refs=math_syllabus.get('program_refs',{})
    for path in sorted(COURSE.glob('math/*.json')):
        if path.name=='syllabus.json': continue
        lesson=read(path); lid=lesson.get('id',path.stem)
        if lid not in math_ids: errors.append(f'{lid}: lesson missing from math syllabus')
        for ref in lesson.get('source_refs',[]):
            if ref not in math_refs: errors.append(f'{lid}: unknown official-program source ref {ref}')
        for prereq in lesson.get('prerequisites',[]):
            if prereq not in math_ids: errors.append(f'{lid}: unknown course prerequisite {prereq}')
    full=0
    for path in sorted(COURSE.glob('math/*.json')):
        if path.name=='syllabus.json': continue
        lesson=read(path); lid=lesson.get('id',path.stem)
        if lesson.get('lesson_quality_status')=='outline_incomplete':
            outlines.append((lid,sum(len(s.get('text','').split()) for s in lesson.get('theory',[]))))
            continue
        word_count=sum(len(section.get('text','').split()) for section in lesson.get('theory',[]))
        checks=[('theory >= 120 words',word_count>=120),('3 worked examples',len(lesson.get('worked_examples',[]))>=3),('5–8 mini-test questions',5<=len(lesson.get('mini_test',[]))<=8),('5–8 summary points',5<=len(lesson.get('summary',[]))<=8),('at least 3 cards',len(lesson.get('cards',[]))>=3),('diagram asset',bool(lesson.get('visualization',{}).get('asset')))]
        for label,ok in checks:
            if not ok: errors.append(f'{lid}: {label} failed (theory words={word_count})')
        for item in lesson.get('mini_test',[]):
            exp=item.get('explanation',{}); choices=item.get('choices',[])
            if not isinstance(item.get('answer'),int) or not 0<=item['answer']<len(choices): errors.append(f"{lid}/{item.get('id')}: answer index invalid")
            if len(exp.get('wrong_options',[]))!=len(choices)-1: errors.append(f"{lid}/{item.get('id')}: wrong-option explanations incomplete")
            if len(exp.get('steps',[]))<2: errors.append(f"{lid}/{item.get('id')}: explanation has fewer than 2 steps")
        asset=lesson.get('visualization',{}).get('asset','').lstrip('/')
        if asset:
            try:
                root=ET.parse(ROOT/asset).getroot()
                if root.tag!='{http://www.w3.org/2000/svg}svg' or root.attrib.get('role')!='img': errors.append(f'{lid}: SVG missing accessible image semantics')
            except (ET.ParseError,OSError): errors.append(f'{lid}: SVG asset missing or invalid')
        full+=1
    if outlines and not args.allow_incomplete:
        errors.extend(f'{lid}: unfinished outline ({words} words), not learner-ready' for lid,words in outlines)
    print(f'Syllabi: {len(subjects)} subjects; full math lessons: {full}; unfinished outlines: {len(outlines)}')
    for lid,words in outlines: print(f'  OUTLINE {lid}: {words} words; excluded from ready lesson count')
    for e in errors: print(f'ERROR {e}')
    if errors: return 1
    print('Course structure OK')
    return 0
if __name__=='__main__': raise SystemExit(main())
