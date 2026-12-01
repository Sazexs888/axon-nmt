// Every formula a learner can see must render with KaTeX in strict mode.
// Scans all JSON under data/ (except raw import dumps and generator templates)
// with the same delimiter rules as app/math_render.js.
import test from 'node:test';
import assert from 'node:assert/strict';
import {createRequire} from 'node:module';
import {readFileSync, readdirSync, statSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import {inlineFormulaTex} from '../app/math_render.js';

const require = createRequire(import.meta.url);
const katex = require('../app/vendor/katex/katex.min.js');
const dataRoot = fileURLToPath(new URL('../data', import.meta.url));
const SKIP = [/^generated\/gemini_pack2\.json$/, /^templates\//];
const SPAN = /\$\$([\s\S]+?)\$\$|\$([^$\n]+?)\$/g;

function* jsonFiles(dir, prefix = '') {
  for (const name of readdirSync(dir)) {
    const path = `${dir}/${name}`, rel = prefix + name;
    if (statSync(path).isDirectory()) yield* jsonFiles(path, `${rel}/`);
    else if (name.endsWith('.json') && !SKIP.some(re => re.test(rel))) yield [rel, path];
  }
}

function* strings(value, path = '') {
  if (typeof value === 'string') yield [path, value];
  else if (Array.isArray(value)) for (let i = 0; i < value.length; i++) yield* strings(value[i], `${path}[${i}]`);
  else if (value && typeof value === 'object') for (const key of Object.keys(value)) yield* strings(value[key], `${path}.${key}`);
}

const problems = {render: [], stray: [], escape: []};
let formulas = 0;
for (const [rel, path] of jsonFiles(dataRoot)) {
  let data;
  try { data = JSON.parse(readFileSync(path, 'utf8')); } catch { continue; }
  for (const [where, text] of strings(data)) {
    if (!text.includes('$')) continue;
    const at = `${rel}${where}`;
    for (const match of text.matchAll(SPAN)) {
      const display = match[1] !== undefined;
      const tex = inlineFormulaTex((display ? match[1] : match[2]).trim(), display);
      formulas++;
      try { katex.renderToString(tex, {throwOnError: true, displayMode: display, strict: 'error'}); }
      catch (error) { problems.render.push(`${at}: $${tex}$ — ${error.message.slice(0, 80)}`); }
      // "\ne", "\text", "\frac", "\beta", "\right" written with a single backslash in JSON
      // become newline/tab/form-feed/backspace/CR + letters.
      if (/[\n\t\f\b\r][a-zA-Z]/.test(match[0])) problems.escape.push(`${at}: ${JSON.stringify(match[0].slice(0, 40))}`);
    }
    if (!/\{\{|\$\{/.test(text) && text.replace(SPAN, '').includes('$')) problems.stray.push(`${at}: ${text.slice(0, 60)}`);
  }
}

test('the content contains formulas (scan is not vacuous)', () => {
  assert.ok(formulas > 10000, `only ${formulas} formulas found`);
});
test('every formula renders with KaTeX in strict mode', () => {
  assert.deepEqual(problems.render, []);
});
test('no LaTeX command was swallowed by a JSON escape (\\ne → newline + e)', () => {
  assert.deepEqual(problems.escape, []);
});
test('no unmatched $ is shown to the learner', () => {
  assert.deepEqual(problems.stray, []);
});
