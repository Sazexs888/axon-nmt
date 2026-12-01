#!/usr/bin/env python3
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
base=json.loads((ROOT/'data/reference/history.json').read_text())
part=json.loads((ROOT/'incoming/gemini/content/reference/history_part2.json').read_text())
unique=[]; existing={}
for sec in base.get('sections', []):
 if sec.get('id') in existing:
  unique[existing[sec['id']]]=sec
 else:
  existing[sec.get('id')]=len(unique); unique.append(sec)
base['sections']=unique
added=0
for sec in part['sections']:
 sec=json.loads(json.dumps(sec,ensure_ascii=False))
 sec['status']='draft'; sec['reviewed_at']=None
 # reviewed corrections
 sec['rule']=sec.get('rule','').replace('ІV','IV').replace('уха','uha')
 sec['title']=sec.get('title','').replace('ІV','IV')
 sec['examples']=[str(x).replace('ІV','IV') for x in sec.get('examples',[])]
 sec['table']=[[str(x).replace('ІV','IV') for x in row] for row in sec.get('table',[])]
 sec['rule']=sec['rule'].replace('Борис Грінченко, ','').replace('(Іван Липа, Борис Грінченко, Микола Міхновський)','(Іван Липа, Микола Міхновський)')
 sec['table']=[[x.replace('Березень 1917 р.','Квітень — травень 1917 р.') if isinstance(x,str) and 'створення Першого українського полку' in x else x for x in row] for row in sec.get('table',[])]
 if sec.get('id') in existing:
  base['sections'][existing[sec['id']]]=sec
 else:
  existing[sec.get('id')]=len(base['sections']); base['sections'].append(sec); added+=1
base['uncertain']=list(base.get('uncertain',[]))+list(part.get('uncertain',[]))+['Дату формування Першого українського полку ім. Б. Хмельницького подано як квітень — травень 1917 р. за редакційною правкою Gemini; потребує предметної перевірки вчителем.']
prov=base.setdefault('provenance',{}); prov['gemini_history_part2']={'source':'gemini-history-part2-2026-11','status':'draft','sections_added':len(part['sections'])}; prov['history_coverage_note']='Розширено підтвердженим draft-файлом Gemini до 2022 р.; потрібна ручна перевірка вчителем.'
base['version']=max(int(base.get('version',1)),1)+1
(ROOT/'data/reference/history.json').write_text(json.dumps(base,ensure_ascii=False,indent=2)+'\n')
print('merged',len(part['sections']),'sections (',added,'new )')
