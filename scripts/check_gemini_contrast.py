#!/usr/bin/env python3
"""Check every imported Gemini theme's learner-facing contrast tokens."""
import json, math, re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
source=(ROOT/'app/gemini_themes.js').read_text(encoding='utf-8')
data=json.loads(source.split('=',1)[1].rsplit(';',1)[0])

def rgb(value):
    match=re.fullmatch(r'oklch\(\s*([\d.]+)\s+([\d.]+)\s+([\d.]+)\s*\)', value)
    if not match: raise ValueError(f'unsupported color {value}')
    L,C,h=map(float,match.groups()); h=math.radians(h); a=C*math.cos(h); b=C*math.sin(h)
    l=(L+0.3963377774*a+0.2158037573*b)**3; m=(L-0.1055613458*a-0.0638541728*b)**3; s=(L-0.0894841775*a-1.291485548*b)**3
    linear=(4.0767416621*l-3.3077115913*m+0.2309699292*s, -1.2684380046*l+2.6097574011*m-0.3413193965*s, -0.0041960863*l-0.7034186147*m+1.707614701* s)
    def transfer(x): return 12.92*x if x <= .0031308 else 1.055*max(x,0)**(1/2.4)-.055
    return tuple(max(0,min(1,transfer(x))) for x in linear)

def luminance(value):
    channels=[x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4 for x in rgb(value)]
    return .2126*channels[0]+.7152*channels[1]+.0722*channels[2]

def ratio(a,b):
    high,low=sorted((luminance(a),luminance(b)),reverse=True); return (high+.05)/(low+.05)

def deuteranopia(rgbv):
    r,g,b=rgbv
    return (0.367736*r+0.860533*g-0.228269*b,
            0.280644*r+0.672251*g+0.047105*b,
            -0.011820*r+0.042940*g+0.968881*b)

def lab(rgbv):
    def lin(v): return v/12.92 if v <= .04045 else ((v+.055)/1.055)**2.4
    r,g,b=[lin(max(0,min(1,v))) for v in rgbv]
    x=(r*.4124+g*.3576+b*.1805)/.95047; y=(r*.2126+g*.7152+b*.0722); z=(r*.0193+g*.1192+b*.9505)/1.08883
    def f(v): return v**(1/3) if v > .008856 else 7.787*v+16/116
    x,y,z=f(x),f(y),f(z)
    return (116*y-16,500*(x-y),200*(y-z))

def delta_e(a,b):
    la,lb=lab(deuteranopia(rgb(a))),lab(deuteranopia(rgb(b)))
    return math.sqrt(sum((x-y)**2 for x,y in zip(la,lb)))
errors=[]
for theme_id,theme in data.items():
    tokens=theme.get('tokens',{})
    for fg,bg,threshold in [('--text','--bg',7),('--text','--surface',7),('--muted','--bg',4.5),('--muted','--surface',4.5),('--accent','--bg',4.5),('--accent','--surface',4.5)]:
        try: value=ratio(tokens[fg],tokens[bg])
        except (KeyError,ValueError) as exc: errors.append(f'{theme_id}: {exc}'); continue
        if value < threshold: errors.append(f'{theme_id}: {fg} on {bg} {value:.2f}:1 < {threshold}:1')
    for key in ('--success','--danger'):
        if key not in tokens: errors.append(f'{theme_id}: missing {key}')
    if all(k in tokens for k in ('--success','--danger','--surface')):
        de = delta_e(tokens['--success'], tokens['--danger'])
        if de < 20: errors.append(f'{theme_id}: deuteranopia ΔE success/danger {de:.1f} < 20')
if errors:
    raise SystemExit('\n'.join(errors))
print(f'Gemini themes contrast OK ({len(data)} themes, 6 pairs each).')
