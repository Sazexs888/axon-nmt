#!/usr/bin/env python3
"""Strict structural audit for the offline subject reference tables."""
import json, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
errors=[]
for path in sorted((ROOT/'data'/'reference').glob('*.json')):
    data=json.loads(path.read_text(encoding='utf-8'))
    seen=set()
    for section in data.get('sections',[]):
        sid=section.get('id')
        if not sid or sid in seen: errors.append(f'{path.name}: duplicate/empty id {sid!r}')
        seen.add(sid)
        if not section.get('rule','').strip(): errors.append(f'{path.name}:{sid}: empty rule')
        if not section.get('skill_tags'): errors.append(f'{path.name}:{sid}: no skill_tags')
        if not section.get('examples'): errors.append(f'{path.name}:{sid}: no examples')
        table=section.get('table')
        if table is not None and (not isinstance(table,list) or len(table)<2 or any(not isinstance(row,list) or not any(str(cell).strip() for cell in row) for row in table)):
            errors.append(f'{path.name}:{sid}: empty/malformed table')
        if isinstance(table, list) and len(table) >= 2 and all(isinstance(row, list) for row in table):
            headers = table[0]
            for row_no, row in enumerate(table[1:], start=2):
                if len(row) != len(headers):
                    errors.append(f'{path.name}:{sid}: table row {row_no} has {len(row)} cells, expected {len(headers)}')
                for cell in row:
                    if isinstance(cell, str) and cell.endswith(', '):
                        errors.append(f'{path.name}:{sid}: table row {row_no} ends with ", "')
            no_apostrophe_col = next((i for i, header in enumerate(headers) if 'без апострофа' in str(header).lower()), None)
            if no_apostrophe_col is not None:
                for row_no, row in enumerate(table[1:], start=2):
                    if no_apostrophe_col < len(row) and any(mark in str(row[no_apostrophe_col]) for mark in ("'", '’')):
                        errors.append(f'{path.name}:{sid}: apostrophe in no-apostrophe column, row {row_no}')
        if any(re.search(r'</?[A-Za-z][^>]*>', str(v)) for v in section.values() if isinstance(v,str)):
            errors.append(f'{path.name}:{sid}: HTML in text')
        if '.p1' in sid or '.p2' in sid: errors.append(f'{path.name}:{sid}: unmerged part')
if errors:
    print('\n'.join(errors)); sys.exit(1)
print(f'Reference audit OK ({sum(1 for _ in (ROOT/"data"/"reference").glob("*.json"))} banks)')
