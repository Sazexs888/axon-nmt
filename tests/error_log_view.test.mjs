import test from 'node:test';
import assert from 'node:assert/strict';
import {createErrorLogView} from '../app/views/error_log.js';
import {escapeHTML, escapeAttr, emptyStateMarkup} from '../app/dom.js';

function setup(state) {
  const fields = Object.fromEntries(['log-subject', 'log-topic', 'log-type', 'log-period', 'error-log'].map(id => [id, {id, value: ''}]));
  const topic = {id: 'math.numbers', title: 'Числа', subjectTitle: 'Математика'};
  const question = {id: 'q1', topic: topic.id, prompt: 'Обчисли <x>', answer: 2, error_type: 'sign'};
  const view = createErrorLogView({
    $: selector => fields[selector.slice(1)],
    getContent: () => ({subjects: [{id: 'math', title: 'Математика'}], error_types: [{id: 'sign', title: 'Знак'}]}),
    getState: () => state,
    allTopics: () => [topic], topicById: id => id === topic.id ? topic : null,
    questionById: id => id === question.id ? question : null,
    fillSelect: (select, options, value) => { select.options = options; select.value = options.some(([key]) => key === value) ? value : ''; },
    filterErrorLog: attempts => attempts,
    escapeHTML, escapeAttr, emptyStateMarkup,
    attemptAnswerLabel: () => '<b>відповідь</b>',
    hypothesisText: () => 'Перевірка триває',
    responseDisplay: (_q, answer) => String(answer),
    modeLabels: {learn: 'Тренування'},
    lessonOrPracticeButton: () => '<button>Тренувати тему</button>',
  });
  return {view, fields};
}

test('error log shows a helpful empty state before any incorrect answers', () => {
  const {view, fields} = setup({attempts: [], hypotheses: [], errorLogClearedAt: 0});
  view.renderErrorLog();
  assert.match(fields['error-log'].innerHTML, /Після неправильної відповіді/);
});

test('error log renders answers, detected error and diagnosis without exposing markup', () => {
  const attempt = {id: 'a1', question: 'q1', topic: 'math.numbers', timestamp: Date.UTC(2026, 10, 11), mode: 'learn', errorTypeId: 'sign', answer: 3};
  const {view, fields} = setup({attempts: [attempt], hypotheses: [{id: 'h1', triggerAttempt: 'a1', status: 'open'}], errorLogClearedAt: 0});
  view.renderErrorLog();
  const html = fields['error-log'].innerHTML;
  assert.match(html, /Обчисли &lt;x&gt;/);
  assert.match(html, /&lt;b&gt;відповідь&lt;\/b&gt;/);
  assert.match(html, /правильна: <b>2<\/b>/);
  assert.match(html, /Можлива причина: Знак/);
  assert.match(html, /data-diagnostic="h1"/);
  assert.doesNotMatch(html, /Обчисли <x>/);
});

test('cleared error log does not reveal attempts hidden by the clear boundary', () => {
  const {view, fields} = setup({attempts: [], hypotheses: [], errorLogClearedAt: Date.now()});
  view.renderErrorLog();
  assert.match(fields['error-log'].innerHTML, /Журнал очищено/);
});

test('each logged mistake can be solved again in one click', () => {
  const attempt = {id: 'a1', question: 'q1', topic: 'math.numbers', timestamp: Date.UTC(2026, 10, 11), mode: 'learn', answer: 3};
  const {view, fields} = setup({attempts: [attempt], hypotheses: [], errorLogClearedAt: 0});
  view.renderErrorLog();
  assert.match(fields['error-log'].innerHTML, /data-open-question="q1"[^>]*>Розв’язати ще раз/);
});
