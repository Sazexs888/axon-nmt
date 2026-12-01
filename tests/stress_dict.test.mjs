// Stress dictionary and the generated stress block must follow the official NMT-2026 list
// (snapshot data/sources/nmt_stress_list_2026.txt, osvita.ua). Added by Claude 2026-11-16
// after the 15.11 audit wrongly flagged official norms as doubtful.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const root = new URL('../', import.meta.url);
const read = (p) => readFileSync(new URL(p, root), 'utf8');
const norm = (w) => w.replace(/'/g, '’');
const official = read('data/sources/nmt_stress_list_2026.txt')
  .split('\n').map((l) => l.trim()).filter((l) => l && !l.startsWith('#')).map(norm);
const officialSet = new Set(official);
const byLower = new Map();
for (const w of official) byLower.set(w.toLowerCase(), (byLower.get(w.toLowerCase()) || 0) + 1);
const dict = JSON.parse(read('data/generated/gemini/reference/ukr_stress_dict.json')).data.items;

test('every dictionary stress is in the official list and is not a homograph', () => {
  for (const item of dict) {
    const s = norm(item.stressed);
    assert.ok(officialSet.has(s), `${item.stressed} немає в офіційному переліку`);
    assert.equal(byLower.get(s.toLowerCase()), 1, `${item.stressed} — омограф, не можна генерувати хибну форму`);
  }
});

test('stress block U1.single.151–210: exactly one correct option per item', () => {
  const qs = JSON.parse(read('data/generated/gemini/ukrainian/ukr_phonetics.json')).questions;
  const block = qs.filter((q) => /^U1\.single\.(1[5-9]\d|20\d|210)$/.test(q.id) && Number(q.id.split('.').pop()) >= 151);
  assert.equal(block.length, 60);
  for (const q of block) {
    assert.ok(!q.hidden, `${q.id} прихований`);
    const ok = q.choices.map((c) => officialSet.has(norm(c)));
    const isErrorTask = /Помилку/.test(q.prompt);
    const target = ok.map((v) => (isErrorTask ? !v : v));
    assert.equal(target.filter(Boolean).length, 1, `${q.id}: має бути рівно одна відповідь`);
    assert.equal(target.indexOf(true), q.answer, `${q.id}: ключ не збігається з переліком`);
  }
});

test('«Наголоси · перелік НМТ» cards come only from the official list', () => {
  const cards = JSON.parse(read('data/generated/vektor1/cards_ukrainian.json')).cards.filter((c) => c.id.startsWith('XU.stress.'));
  assert.ok(cards.length >= 200);
  const V = 'аеєиіїоуюя';
  for (const c of cards) {
    // back «агроно́мія» → official «агронОмія»
    const official = norm(c.back.replace(/(.)́/g, (_, ch) => ch.toUpperCase()));
    assert.ok(officialSet.has(official), `${c.id}: ${c.back} не з переліку`);
    assert.equal([...c.back].filter((ch) => ch === '́').length, 1, c.id);
    assert.ok([...c.back.replace(/́/g, '')].some((ch) => V.includes(ch)), c.id);
  }
});
