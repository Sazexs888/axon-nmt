import test from 'node:test';
import assert from 'node:assert/strict';
import {createRequire} from 'node:module';
import {readFileSync, readdirSync} from 'node:fs';
import {formatNumericOption, inlineFormulaTex} from '../app/math_render.js';

const require = createRequire(import.meta.url);
const katex = require('../app/vendor/katex/katex.min.js');
const seed = JSON.parse(readFileSync(new URL('../data/seed_content.json', import.meta.url), 'utf8'));
const generated = JSON.parse(readFileSync(new URL('../data/generated/math_items.json', import.meta.url), 'utf8'));
const officialBanks = readdirSync(new URL('../data/official/math/', import.meta.url))
  .filter(name => name.endsWith('.json') && name !== 'index.json')
  .map(name => JSON.parse(readFileSync(new URL(`../data/official/math/${name}`, import.meta.url), 'utf8')));

function strings(value, output = []) {
  if (typeof value === 'string') output.push(value);
  else if (Array.isArray(value)) value.forEach(item => strings(item, output));
  else if (value && typeof value === 'object') Object.values(value).forEach(item => strings(item, output));
  return output;
}

test('every delimited formula in learner-facing mathematics parses with local KaTeX', () => {
  const math = seed.subjects.find(subject => subject.id === 'math');
  const corpus = [...strings(math), ...strings(generated.questions), ...strings(generated.misconceptions), ...officialBanks.flatMap(bank => strings(bank.questions))];
  let count = 0;
  for (const text of corpus) {
    for (const match of text.matchAll(/\$\$([\s\S]+?)\$\$|\$([^$\n]+?)\$/g)) {
      const tex = (match[1] ?? match[2]).trim();
      assert.ok(tex, `empty formula in ${text}`);
      assert.doesNotThrow(() => katex.renderToString(tex, {throwOnError: true, strict: 'error', output: 'htmlAndMathml'}), `${tex} in ${text}`);
      count++;
    }
  }
  assert.ok(count > 300, `expected broad math markup coverage; got ${count}`);
});

test('learner-facing mathematics has balanced delimiters and no raw TeX outside formulas', () => {
  const math = seed.subjects.find(subject => subject.id === 'math');
  const corpus = [...strings(math), ...strings(generated.questions), ...strings(generated.misconceptions), ...officialBanks.flatMap(bank => strings(bank.questions))];
  const rawTex = /\\(?:d?frac|sqrt|log|sin|cos|tan|cdot|pi|angle|triangle|left|right|begin|end)\b|\^\{|_\{/;
  for (const text of corpus) {
    assert.equal((text.match(/(?<!\\)\$/g) || []).length % 2, 0, `unbalanced $ delimiter: ${text}`);
    const outside = text.replace(/\$\$[\s\S]*?\$\$|\$(?:[^$\\]|\\.)*\$/g, '');
    assert.doesNotMatch(outside, rawTex, `raw TeX outside math delimiters: ${text}`);
  }
});

test('KaTeX assets and all locally referenced fonts are present for offline use', () => {
  const css = readFileSync(new URL('../app/vendor/katex/katex.min.css', import.meta.url), 'utf8');
  for (const [, file] of css.matchAll(/url\((?:\.\/)?fonts\/([^)'?#]+\.woff2)/g)) {
    assert.doesNotThrow(() => readFileSync(new URL(`../app/vendor/katex/fonts/${file}`, import.meta.url)));
  }
  assert.match(readFileSync(new URL('../app/sw.js', import.meta.url), 'utf8'), /vendor\/katex\/katex\.min\.js/);
  assert.match(readFileSync(new URL('../app/sw.js', import.meta.url), 'utf8'), /official\/math\/index\.json/);
});

test('numeric answer choices use a mathematical minus sign', () => {
  for (const input of ['-2', '-1', '-12,5']) {
    const output = formatNumericOption(input);
    assert.match(output, /^−\d/);
    assert.doesNotMatch(output, /^-\d/);
  }
  assert.equal(formatNumericOption('x-2'), 'x-2');
});

test('learner-facing numeric answer choices use a decimal comma', () => {
  const math = seed.subjects.find(subject => subject.id === 'math');
  const questions = [...math.questions, ...generated.questions, ...officialBanks.flatMap(bank => bank.questions)];
  for (const question of questions) {
    for (const choice of question.choices || []) {
      const plain = choice.replace(/^\$|\$$/g, '').trim();
      assert.doesNotMatch(plain, /^[−-]?\d+\.\d+$/, `${question.id}: ${choice}`);
    }
    if (question.type === 'short_answer' || question.answer !== undefined && typeof question.answer === 'string') {
      assert.doesNotMatch(String(question.answer), /^[−-]?\d+\.\d+$/, `${question.id}: short answer ${question.answer}`);
    }
  }
});

test('inline fractions are promoted to display-style size and remain valid KaTeX', () => {
  const tex = inlineFormulaTex(String.raw`\frac{1}{2}+\frac{x}{3}`);
  assert.equal(tex, String.raw`\dfrac{1}{2}+\dfrac{x}{3}`);
  assert.doesNotThrow(() => katex.renderToString(tex, {throwOnError: true, strict: 'error', output: 'htmlAndMathml'}));
  assert.equal(inlineFormulaTex(String.raw`\frac{1}{2}`, true), String.raw`\frac{1}{2}`);
});
