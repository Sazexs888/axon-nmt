import test from 'node:test';
import assert from 'node:assert/strict';
import {createDiagnosticView} from '../app/views/diagnostics.js';
import {escapeHTML, emptyStateMarkup} from '../app/dom.js';

function makeView(state, questions = []) {
  const box = {innerHTML: ''};
  const topicRows = [
    {id: 'math.equations', title: 'Рівняння', subjectTitle: 'Математика'},
    {id: 'math.numbers', title: 'Числа', subjectTitle: 'Математика', lesson: true},
  ];
  const view = createDiagnosticView({
    $: () => box, getState: () => state,
    topicById: id => topicRows.find(topic => topic.id === id),
    questionById: id => questions.find(question => question.id === id),
    attemptAnswerLabel: attempt => attempt.answer,
    escapeHTML,
    hypothesisText: row => row.status === 'open' ? 'Перевірка триває' : 'Є ознака прогалини',
    emptyStateMarkup,
    lessonOrPracticeButton: (_topic, label) => `<button>${escapeHTML(label)}</button>`,
  });
  return {view, box};
}

test('diagnostic center shows an honest empty state when there are no checks', () => {
  const {view, box} = makeView({hypotheses: [], attempts: []});
  view.renderDiagnosticCenter();
  assert.match(box.innerHTML, /Перевірок поки немає/);
  assert.match(box.innerHTML, /Одна помилка не є діагнозом/);
});

test('diagnostic center escapes learner data and offers the second probe', () => {
  const state = {
    hypotheses: [{id: 'h-1', topic: 'math.equations', prerequisite: 'math.numbers', status: 'open', question: 'q2', triggerAttempt: 'a0', evidence: [{question: 'q1', attemptId: 'a1', correct: false}]}],
    attempts: [{id: 'a0', question: 'q0'}, {id: 'a1', question: 'q1', answer: '<b>&'}],
  };
  const questions = [
    {id: 'q0', prompt: 'Помилка <script>'},
    {id: 'q1', prompt: 'Порівняй <числа>'},
  ];
  const {view, box} = makeView(state, questions);
  view.renderDiagnosticCenter();
  assert.match(box.innerHTML, /&lt;script&gt;/);
  assert.match(box.innerHTML, /&lt;числа&gt;/);
  assert.match(box.innerHTML, /&lt;b&gt;&amp;/);
  assert.match(box.innerHTML, /Пройти перевірку 2 із 2/);
  assert.doesNotMatch(box.innerHTML, /<script>/);
});

test('a supported prerequisite points to its lesson when one is available', () => {
  const {view} = makeView({hypotheses: [], attempts: []});
  assert.match(view.diagnosticNextStep({status: 'supported', topic: 'math.equations', prerequisite: 'math.numbers'}), /Повторити урок/);
});
