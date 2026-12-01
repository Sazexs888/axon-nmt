import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
const bank = JSON.parse(fs.readFileSync(new URL('../data/generated/gemini_bank.json', import.meta.url)));

test('Gemini bank is imported as draft with stable choice order', () => {
  assert.equal(bank.format, 'vektor-gemini-bank');
  assert.equal(bank.questions.length, 200);
  assert.deepEqual(Object.fromEntries(['math','ukrainian','history','english'].map(s => [s, bank.questions.filter(q => q.subject === s).length])), {math:40, ukrainian:60, history:60, english:40});
  const ids = new Set();
  for (const q of bank.questions) {
    assert.ok(!ids.has(q.id)); ids.add(q.id);
    assert.equal(q.status, 'draft'); assert.equal(q.reviewed_at, null);
    assert.ok(Array.isArray(q.choices) && q.choices.length >= 4);
    assert.ok(Number.isInteger(q.answer) && q.answer >= 0 && q.answer < q.choices.length);
    assert.equal(new Set(q.choices).size, q.choices.length);
    assert.ok(!q.choices.some(c => /жоден із наведених|none of the above|none of the listed/i.test(c)));
  }
});

test('Gemini mathematics uses balanced KaTeX delimiters', () => {
  for (const q of bank.questions.filter(q => q.subject === 'math')) {
    const strings = [q.prompt, q.stimulus, ...(q.choices || []), q.explanation?.idea, ...(q.explanation?.steps || []), q.explanation?.answer, ...(q.explanation?.wrong_options || [])].filter(Boolean).join('\n');
    assert.equal((strings.match(/\$/g) || []).length % 2, 0, q.id);
    assert.equal((strings.match(/\\\(/g) || []).length, (strings.match(/\\\)/g) || []).length, q.id);
  }
});
