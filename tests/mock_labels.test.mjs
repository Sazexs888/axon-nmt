// Library cards promise an exact task count; it must match the visible items of each variant
// (hidden items are dropped at start), otherwise the card says 30 and the exam shows 26.
import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
// app.js was split into modules in task 66; appSource() reads all of them (see tests/app_source.mjs).
import {appSource} from './app_source.mjs';

const app = appSource();
const manifest = JSON.parse(readFileSync(new URL('../data/generated/vektor1/manifest.json', import.meta.url), 'utf8'));
const hidden = new Set(manifest.hidden_ids || []);

for (const [file, prefix] of [['mock_ukrainian', 'mockUkrainian'], ['mock_history', 'mockHistory']]) {
  test(`${prefix} library labels match visible items`, () => {
    const data = JSON.parse(readFileSync(new URL(`../data/generated/vektor1/${file}.json`, import.meta.url), 'utf8'));
    for (const variant of data.variants) {
      const visible = (variant.items || variant.questions).filter(q => !q.hidden && !hidden.has(q.id)).length;
      const match = new RegExp(`\\['${prefix}${variant.variant}','[^']+','(\\d+) завдан`).exec(app);
      assert.ok(match, `${prefix}${variant.variant}: card without an exact count`);
      assert.equal(Number(match[1]), visible, `${prefix}${variant.variant}`);
    }
  });
}
