#!/usr/bin/env python3
"""Check text/surface, accent text, button labels, and focus-ring WCAG AA pairs."""
import re
from pathlib import Path

CSS=(Path(__file__).resolve().parents[1]/'app'/'styles.css').read_text(encoding='utf-8')

def tokens(block):
    return {name:color for name,color in re.findall(r'--([\w-]+):\s*(#[0-9a-fA-F]{3,6})',block)}

def latest(pattern):
    found=re.findall(pattern,CSS)
    if not found: raise SystemExit(f'missing CSS token block: {pattern}')
    out={}
    for block in found:out.update(tokens(block))
    return out

def luminance(color):
    color=color.lstrip('#')
    if len(color)==3:color=''.join(ch*2 for ch in color)
    channels=[int(color[i:i+2],16)/255 for i in (0,2,4)]
    values=[x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4 for x in channels]
    return .2126*values[0]+.7152*values[1]+.0722*values[2]

def ratio(a,b):
    high,low=sorted((luminance(a),luminance(b)),reverse=True)
    return (high+.05)/(low+.05)

root=latest(r':root\{([^}]*)\}')
light=latest(r'body\[data-theme="light"\]\{([^}]*)\}')
themes={'dark':root,'light':light}
errors=[]
for theme,t in themes.items():
    for fg in ('text','muted','subtle'):
        for bg in ('bg','surface'):
            value=ratio(t[fg],t[bg]);print(f'{theme} {fg}/{bg}: {value:.2f}:1')
            if value<4.5:errors.append(f'{theme} {fg} on {bg} <4.5:1')
    focus=t.get('focus')
    if focus:
        for bg in ('bg','surface'):
            value=ratio(focus,t[bg]);print(f'{theme} focus/{bg}: {value:.2f}:1')
            if value<3:errors.append(f'{theme} focus indicator on {bg} <3:1')

accents=('violet','mint','blue','amber','rose','cyan','coral','green')
for theme in ('dark','light'):
    on=themes[theme].get('on-accent')
    if not on:errors.append(f'{theme}: missing --on-accent');continue
    for accent in accents:
        pattern=rf'body\[data-theme="{theme}"\]\[data-accent="{accent}"\]\{{([^}}]*)\}}'
        match=re.findall(pattern,CSS)
        if not match:errors.append(f'{theme}/{accent}: missing accent tokens');continue
        values={}
        for block in match:values.update(tokens(block))
        color=values.get('accent')
        if not color:errors.append(f'{theme}/{accent}: missing --accent');continue
        value=ratio(on,color);print(f'{theme} {accent} button-label/accent: {value:.2f}:1')
        if value<4.5:errors.append(f'{theme}/{accent}: button label on accent <4.5:1')
        for bg in ('bg','surface'):
            value=ratio(color,themes[theme][bg]);print(f'{theme} {accent} accent/{bg}: {value:.2f}:1')
            if value<4.5:errors.append(f'{theme}/{accent}: accent text on {bg} <4.5:1')

# Audit every named palette combined with every accent, not only generic
# light/dark mode. New palettes must provide their own readable base tokens.
palette_defs={name:tokens(block) for name,block in re.findall(r'body\[data-palette="([^"]+)"\]\{([^}]*)\}',CSS)}
palette_base={'warm-paper':'light','sepia':'light','white':'light','mint-pastel':'light','lavender':'light','contrast-light':'light','graphite':'dark','night-blue':'dark','chocolate':'dark','oled':'dark','forest':'dark','contrast-dark':'dark'}
for palette,base in palette_base.items():
    values={**themes[base],**palette_defs.get(palette,{})}
    if not {'bg','surface','text','muted','subtle','focus'} <= values.keys():
        errors.append(f'{palette}: missing complete palette tokens');continue
    for fg in ('text','muted','subtle'):
        for bg in ('bg','surface'):
            value=ratio(values[fg],values[bg])
            if value<4.5:errors.append(f'{palette} {fg} on {bg} <4.5:1 ({value:.2f})')
    correct=values.get('correct-text','#176b4a' if base=='light' else '#8de3bf')
    wrong=values.get('wrong-text','#a3263b' if base=='light' else '#ff9bab')
    for label,color in (('correct answer',correct),('incorrect answer',wrong)):
        for bg in ('bg','surface'):
            value=ratio(color,values[bg])
            if value<4.5:errors.append(f'{palette} {label} text on {bg} <4.5:1 ({value:.2f})')
    for accent in accents:
        pattern=rf'body\[data-theme="{base}"\]\[data-accent="{accent}"\]\{{([^}}]*)\}}'
        blocks=re.findall(pattern,CSS); accent_tokens={}
        for block in blocks:accent_tokens.update(tokens(block))
        color=accent_tokens.get('accent')
        if not color:errors.append(f'{base}/{accent}: missing accent tokens');continue
        button_text='#000000' if palette=='contrast-dark' else values.get('on-accent','#fff' if base=='light' else '#171421')
        value=ratio(button_text,color)
        if value<4.5:errors.append(f'{palette}/{accent}: button label on accent <4.5:1 ({value:.2f})')
        for bg in ('bg','surface'):
            value=ratio(color,values[bg])
            if value<4.5:errors.append(f'{palette}/{accent}: accent on {bg} <4.5:1 ({value:.2f})')

# Explicitly report the light-theme UI labels that were hard to read. These
# components use --muted or --accent, so check their pairs for every accent.
semantic_pairs={
    'question count': 'muted',
    'question metadata': 'muted',
    'topic eyebrow': 'muted',
    'sidebar subject links': 'muted',
    'planner and navigation links': 'accent',
    'question topic label': 'accent',
}
light_accents={}
for accent in accents:
    pattern=rf'body\[data-theme="light"\]\[data-accent="{accent}"\]\{{([^}}]*)\}}'
    matches=re.findall(pattern,CSS)
    values=dict(light)
    for block in matches:values.update(tokens(block))
    light_accents[accent]=values
for accent,values in light_accents.items():
    for label,token in semantic_pairs.items():
        for bg in ('bg','surface'):
            value=ratio(values[token],values[bg])
            print(f'light {accent} {label}/{bg}: {value:.2f}:1')
            if value<4.5:errors.append(f'light {accent} {label} on {bg} <4.5:1')

required_light_rules=(
    'body[data-theme="light"] .question-count',
    'body[data-theme="light"] .question-meta',
    'body[data-theme="light"] .eyebrow',
    'body[data-theme="light"] .subject-shortcut',
    'body[data-theme="light"] .text-button',
    'body[data-theme="light"] .question-topic',
)
for selector in required_light_rules:
    if selector not in CSS:errors.append(f'missing explicit light-theme text rule: {selector}')
if errors:raise SystemExit('\n'.join(errors))
print('All checked text, button, and focus pairs meet WCAG AA thresholds.')
