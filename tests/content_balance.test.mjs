// Answer keys must not be guessable from the shape of the options.
import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync, readdirSync} from 'node:fs';
import {fileURLToPath} from 'node:url';

const dir = fileURLToPath(new URL('../data/generated/gemini/history/', import.meta.url));
const visibleSingles = readdirSync(dir).filter(name => name.endsWith('.json'))
  .flatMap(name => JSON.parse(readFileSync(dir + name, 'utf8')).questions)
  .filter(q => (q.type || 'single_choice') === 'single_choice' && !q.hidden);

test('history bank: the longest option is the key in at most 35% of visible items', () => {
  const longest = visibleSingles.filter(q => {
    const lengths = q.choices.map(c => String(c).length);
    return lengths[q.answer] > Math.max(...lengths.filter((_, i) => i !== q.answer));
  }).length;
  assert.ok(visibleSingles.length > 500, 'scan is not vacuous');
  assert.ok(longest / visibleSingles.length <= 0.35, `longest-is-key share ${(longest / visibleSingles.length).toFixed(2)}`);
});

test('history bank: no visible key is 1.5× longer than every distractor', () => {
  const giveaways = visibleSingles.filter(q => {
    const lengths = q.choices.map(c => String(c).length);
    return lengths[q.answer] >= 1.5 * Math.max(...lengths.filter((_, i) => i !== q.answer));
  }).map(q => q.id);
  assert.deepEqual(giveaways, []);
});

test('mock exams: matching keys are not the identity order', () => {
  for (const file of ['../data/generated/gemini/mock/english.json', '../data/generated/gemini/mock/math.json', '../data/generated/vektor1/mock_history.json']) {
    const data = JSON.parse(readFileSync(fileURLToPath(new URL(file, import.meta.url)), 'utf8'));
    const matching = data.variants.flatMap(v => v.items).filter(i => i.type === 'matching' && Array.isArray(i.answer));
    const identity = matching.filter(i => i.answer.every((a, k) => a === k)).length;
    assert.ok(identity <= Math.ceil(matching.length * 0.1), `${file}: ${identity}/${matching.length} matching keys are 1-2-3-4`);
  }
});
