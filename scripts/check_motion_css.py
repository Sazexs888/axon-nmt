#!/usr/bin/env python3
"""Fail if authored CSS motion stops using compositor-safe properties/tokens."""
from __future__ import annotations
import re
from pathlib import Path

CSS = Path(__file__).resolve().parents[1] / 'app' / 'styles.css'
source = CSS.read_text(encoding='utf-8')
errors: list[str] = []
required = ('--ease-out:', '--ease-in-out:', '--spring:', '--dur-1:', '--dur-2:', '--dur-3:', '--dur-4:', '--dur-ambient:')
for token in required:
    if token not in source:
        errors.append(f'missing motion token {token[:-1]}')

reduced_ranges = [m.span() for m in re.finditer(r'@media\s*\([^)]*prefers-reduced-motion[^)]*\)[^{]*\{', source)]
def is_in_reduced(offset: int) -> bool:
    return any(start <= offset < end for start, end in reduced_ranges)

for match in re.finditer(r'\btransition\s*:\s*([^;}]+)', source):
    value = match.group(1).strip()
    if value.startswith('none'):
        continue
    for item in value.split(','):
        prop = item.strip().split()[0]
        if prop not in {'transform', 'opacity'}:
            errors.append(f'transition uses {prop}: {value}')
    if not is_in_reduced(match.start()) and not re.search(r'var\(--dur-(?:[1-4]|ambient)\)', value):
        errors.append(f'transition has no duration token: {value}')
    if not is_in_reduced(match.start()) and not any(token in value for token in ('var(--ease-out)', 'var(--ease-in-out)', 'var(--spring)')):
        errors.append(f'transition has no timing token: {value}')

for match in re.finditer(r'\banimation\s*:\s*([^;}]+)', source):
    value = match.group(1).strip()
    if value.startswith('none'):
        continue
    if not is_in_reduced(match.start()) and not re.search(r'var\(--dur-(?:[1-4]|ambient)\)', value):
        errors.append(f'animation has no duration token: {value}')

for match in re.finditer(r'@keyframes\s+[^\s{]+\s*\{', source):
    depth = 1
    cursor = match.end()
    while cursor < len(source) and depth:
        if source[cursor] == '{': depth += 1
        elif source[cursor] == '}': depth -= 1
        cursor += 1
    body = source[match.end():cursor - 1]
    for prop in re.findall(r'(?:^|[;{])\s*([a-z-]+)\s*:', body):
        if prop not in {'transform', 'opacity'}:
            errors.append(f'keyframe animates layout/paint property {prop}')

if errors:
    print('MOTION CSS FAIL')
    print('\n'.join(f'- {error}' for error in errors))
    raise SystemExit(1)
print('MOTION CSS OK: tokenized transitions/animations; keyframes use transform/opacity only')
