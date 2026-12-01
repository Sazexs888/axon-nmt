// Course lessons: every lesson the course shows must be well-formed for a learner.
import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {fileURLToPath} from 'node:url';

const root = fileURLToPath(new URL('../data/course/', import.meta.url));
const index = JSON.parse(readFileSync(`${root}index.json`, 'utf8'));
const lessons = Object.entries(index).flatMap(([subject, ids]) => ids.map(id => [id, JSON.parse(readFileSync(`${root}${subject}/${id}.json`, 'utf8'))]));
const QA_NOTES = /помилк[уи] ключа|ручної перевірки|позначено для|\?\s*Перевірка|TODO|FIXME/i;
const norm = value => String(value).toLowerCase().replace(/\(інший випадок\)/g, '').replace(/[\s;:!«»"'’]+/g, '').replace(/[.]$/, '');

test('course index lists existing lessons', () => {
  assert.ok(lessons.length >= 15);
});

for (const [id, lesson] of lessons) {
  test(`${id}: mini-test keys are valid and options are distinct`, () => {
    for (const [i, q] of (lesson.mini_test || []).entries()) {
      const where = `${id} q${i + 1}`;
      assert.ok(Array.isArray(q.choices) && q.choices.length >= 3, `${where}: at least three options`);
      assert.ok(Number.isInteger(q.answer) && q.answer >= 0 && q.answer < q.choices.length, `${where}: key in range`);
      const seen = new Set(q.choices.map(norm));
      assert.equal(seen.size, q.choices.length, `${where}: duplicate options ${JSON.stringify(q.choices)}`);
      assert.doesNotMatch(JSON.stringify(q.explanation || ''), QA_NOTES, `${where}: reviewer notes leak to learners`);
    }
  });
  test(`${id}: worked examples and traps have content`, () => {
    for (const example of lesson.worked_examples || []) {
      const text = typeof example === 'string' ? example : (example.title || example.prompt || '') + (example.answer || example.solution || '');
      assert.ok(text.trim(), `${id}: empty worked example`);
    }
    for (const trap of lesson.common_traps || []) assert.ok((typeof trap === 'string' ? trap : trap.trap || '').trim(), `${id}: empty trap`);
    assert.doesNotMatch(JSON.stringify(lesson.theory || ''), /Урок [\w.]+ розділ \d|Розділа /, `${id}: generator leftovers in theory`);
  });
}

test('normalizeLesson maps both lesson schemas to what the reader renders', async () => {
  globalThis.document ??= undefined;
  const {normalizeLesson} = await import('../app/course.js');
  const lesson = normalizeLesson({worked_examples: [{prompt: 'x+1=2', solution: '1', explanation: 'Відніми 1.'}, {title: 'T', steps: ['a'], answer: 'b'}], common_traps: ['Пастка', {trap: 'P', fix: 'F'}]});
  assert.deepEqual(lesson.worked_examples[0], {title: 'x+1=2', steps: ['Відніми 1.'], answer: '1', check: ''});
  assert.deepEqual(lesson.worked_examples[1], {title: 'T', steps: ['a'], answer: 'b', check: ''});
  assert.deepEqual(lesson.common_traps, [{trap: 'Пастка', fix: ''}, {trap: 'P', fix: 'F'}]);
});

// Task 65: 70 lessons store their picture as a file (visualization.asset) and it was never shown.
test('course asset illustrations resolve inside the app and reject anything else', async () => {
  const {courseAssetUrl} = await import('../app/course.js');
  const base = 'https://sazexs888.github.io/AXON/app/course.js';
  assert.equal(courseAssetUrl('/data/course/math/visuals/math.equations.03.svg', base), 'https://sazexs888.github.io/AXON/data/course/math/visuals/math.equations.03.svg');
  for (const bad of ['', 'https://evil.example/x.svg', '/data/course/math/visuals/../../../app/app.js', '/data/course/math/x.svg', 'javascript:alert(1)', '/data/course/math/visuals/x.svg" onerror="x']) {
    assert.equal(courseAssetUrl(bad, base), '', bad);
  }
});

test('every lesson picture file referenced by a lesson exists and is accepted', async () => {
  const {courseAssetUrl} = await import('../app/course.js');
  const {readFileSync, existsSync, readdirSync} = await import('node:fs');
  const root = new URL('../', import.meta.url);
  let assets = 0;
  for (const subject of ['math', 'ukrainian', 'history', 'english']) {
    for (const name of readdirSync(new URL(`data/course/${subject}/`, root)).filter(n => n.endsWith('.json') && n !== 'syllabus.json')) {
      const lesson = JSON.parse(readFileSync(new URL(`data/course/${subject}/${name}`, root), 'utf8'));
      const asset = lesson?.visualization?.asset;
      if (!asset || lesson.visualization.kind) continue;
      assets += 1;
      assert.ok(courseAssetUrl(asset), `${lesson.id}: asset path rejected: ${asset}`);
      assert.ok(existsSync(new URL(asset.replace(/^\//, ''), root)), `${lesson.id}: missing file ${asset}`);
      assert.ok(String(lesson.visualization.alt || '').trim(), `${lesson.id}: picture needs alt text`);
    }
  }
  assert.ok(assets >= 70, `expected ≥70 file illustrations, got ${assets}`);
});
