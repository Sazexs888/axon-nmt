import json, re, shutil
from pathlib import Path
R=Path(__file__).resolve().parents[1]; base=R/'data/generated/gemini'
for subject in ('history','ukrainian'):
 src=base/f'{subject}.json'; data=json.loads(src.read_text()); out=base/subject; out.mkdir(exist_ok=True)
 groups={}
 for q in data['questions']:
  topic=q.get('topic') or 'untagged'; safe=re.sub(r'[^a-zA-Z0-9_-]+','_',topic).strip('_').lower() or 'untagged'; groups.setdefault(safe,[]).append(q)
 chunks={}
 for safe, rows in sorted(groups.items()):
  fn=f'{safe}.json'; payload={'format':'vektor-gemini-subject-chunk','version':1,'source':data.get('source'),'subject':subject,'topic':rows[0].get('topic'),'questions':rows}
  (out/fn).write_text(json.dumps(payload,ensure_ascii=False,separators=(',',':'))+'\n'); chunks[rows[0].get('topic') or 'untagged']={'file':f'{subject}/{fn}','count':len(rows),'bytes':(out/fn).stat().st_size}
 idx={'format':'vektor-gemini-subject-index','version':1,'subject':subject,'source':data.get('source'),'chunks':chunks,'count':len(data['questions'])}
 (base/f'{subject}_index.json').write_text(json.dumps(idx,ensure_ascii=False,indent=2)+'\n')
 src.unlink()
 print(subject,len(data['questions']),len(chunks),sum(x['bytes'] for x in chunks.values()))
manifest=json.loads((base/'manifest.json').read_text())
manifest['subjects']['history']={'index':'history_index.json','lazy_by':'topic'}; manifest['subjects']['ukrainian']={'index':'ukrainian_index.json','lazy_by':'topic'}
manifest['chunking']={'strategy':'topic','subjects':{'history':'history_index.json','ukrainian':'ukrainian_index.json'},'note':'Subject entry loads only the small topic index; selected topic chunk is fetched on demand.'}
(base/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
