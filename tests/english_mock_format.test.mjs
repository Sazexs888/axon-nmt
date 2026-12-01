// English mock variants must follow the NMT-2026 layout for tasks 11–22 (Claude 2026-11-16):
// 11–19 — three "description → feature" blocks, 20–22 — "beginning → ending"; 8 options A–H, 3 keys.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const mock = JSON.parse(readFileSync(new URL('../data/generated/gemini/mock/english.json', import.meta.url), 'utf8'));

test('english mock 11–22 use NMT-2026 matching with 8 options', () => {
  for (const variant of mock.variants) {
    assert.deepEqual(variant.format_differs_from_nmt, [], `variant ${variant.variant}`);
    const sequences = [];
    for (const n of [11, 14, 17, 20]) {
      const item = variant.items.find((q) => q.n === n);
      assert.equal(item.type, 'matching');
      assert.equal(item.left.length, 3);
      assert.equal(item.right.length, 8);
      assert.equal(new Set(item.right).size, 8);
      assert.equal(new Set(item.answer).size, 3);
      assert.ok(item.answer.every((a) => Number.isInteger(a) && a >= 0 && a < 8));
      assert.equal(item.explanation.pairs.length, 3);
      assert.ok(item.stimulus.length > 200, 'texts are present');
      sequences.push(item.answer.join(','));
    }
    assert.ok(new Set(sequences).size >= 3, `variant ${variant.variant}: key order repeats`);
  }
});
