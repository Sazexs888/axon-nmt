import test from 'node:test';
import assert from 'node:assert/strict';
import {buildNmt2026Practice, NMT_2026_SUBJECTS} from '../app/exam_builder.js';
import {fileURLToPath} from 'node:url';

const subjects = ['math', 'ukrainian', 'history', 'english'];

test('2026 practice blocks use only sourced questions for the selected subject and sort by source number', () => {
  for (const subjectId of subjects) {
    const source = NMT_2026_SUBJECTS[subjectId].source;
    const questions = [
      {id: 'later', source, original_number: 9},
      {id: 'wrong-subject', source: 'other', original_number: 1},
      {id: 'first', source, original_number: 1},
    ];
    const block = buildNmt2026Practice(subjectId, questions);
    assert.deepEqual(block.questions.map(question => question.id), ['first', 'later']);
    assert.ok(block.questions.every(question => question.subjectId === subjectId));
    assert.equal(block.timerSeconds, 3600);
    assert.equal(block.complete, false);
  }
});

test('a block is called complete only when the official target count is present', () => {
  for (const subjectId of subjects) {
    const spec = NMT_2026_SUBJECTS[subjectId];
    const questions = Array.from({length: spec.target + 2}, (_, index) => ({
      id: `${subjectId}-${index + 1}`, source: spec.source, original_number: index + 1,
    }));
    const block = buildNmt2026Practice(subjectId, questions);
    assert.equal(block.questions.length, spec.target);
    assert.equal(block.complete, true);
  }
});

test('unknown subjects cannot silently create a mock exam', () => {
  assert.throws(() => buildNmt2026Practice('biology', []), /Невідомий предмет/);
});

test('current 2026 source banks match the completeness claims shown in the app', async () => {
  const {readFile} = await import('node:fs/promises');
  const cases = [
    ['math', '../data/official/math/nmt-2026-demo.json', 22, true],
    // Claude 2026-11-17: додано №1–2, 16–30 з PDF УЦОЯО (ключі звірено з таблицею) — набір повний.
    ['ukrainian', '../data/official/ukrainian/nmt-2026-demo.json', 30, true],
    // Claude 2026-11-17: додано №13, 16, 17 (зображення описано текстом, ключі за таблицею УЦОЯО).
    ['history', '../data/official/history/nmt-2026-demo.json', 23, false],
    ['english', '../data/official/english/nmt-2026-demo.json', 20, false],
  ];
  for (const [subjectId, relative, expectedCount, complete] of cases) {
    const bank = JSON.parse(await readFile(fileURLToPath(new URL(relative, import.meta.url)), 'utf8'));
    const block = buildNmt2026Practice(subjectId, bank.questions);
    assert.equal(block.questions.length, expectedCount, subjectId);
    assert.equal(block.complete, complete, subjectId);
    assert.ok(block.questions.every((question, index) => index === 0 || question.original_number >= block.questions[index - 1].original_number));
  }
});
