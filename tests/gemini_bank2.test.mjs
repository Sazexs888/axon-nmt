import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {scoreAnswer} from '../app/model.js';
const bank=JSON.parse(fs.readFileSync(new URL('../data/generated/gemini_bank2.json',import.meta.url)));
test('Gemini №4 imports all reviewed multi-format draft questions',()=>{
 assert.equal(bank.questions.length,84); const ids=new Set();
 for(const q of bank.questions){assert.ok(!ids.has(q.id));ids.add(q.id);assert.equal(q.status,'draft');assert.equal(q.reviewed_at,null);assert.ok(q.skills.length);if(q.type==='matching'){assert.equal(Object.keys(q.answer).length,q.left.length);assert.equal(new Set(Object.values(q.answer)).size,q.left.length);} else if(q.type==='ordering'){assert.deepEqual([...q.answer].sort((a,b)=>a-b),q.items.map((_,i)=>i));} else {assert.equal(q.type,'short_answer');assert.ok(q.accepted_answers.includes(q.answer));}}
});
test('new formats score partial matching, decimal comma and exact ordering',()=>{
 const m=bank.questions.find(q=>q.type==='matching'); const r=scoreAnswer(m,{0:m.answer['0'],1:m.answer['1'],2:99,3:m.answer['3']});assert.equal(r.score,r.max-1);
 const s=bank.questions.find(q=>q.type==='short_answer'&&q.answer.includes(','));assert.ok(s);assert.equal(scoreAnswer(s,s.answer.replace(',', '.') ).correct,true);
 const o=bank.questions.find(q=>q.type==='ordering');assert.equal(scoreAnswer(o,o.answer).correct,true);
});
