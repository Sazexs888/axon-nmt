import test from 'node:test';
import assert from 'node:assert/strict';
import {questionCounterLabel, nextAfterAnswerLabel, taskCountLabel, shortExplanation} from '../app/practice_labels.js';
import {planMinutes, searchCountText} from '../app/learning_tools.js';
import {pluralUk} from '../app/model.js';

test('the counter shows the end of a finite set and only the number for open practice', () => {
  assert.equal(questionCounterLabel({index: 2, total: 22, finite: true, mode: 'exam'}), 'Завдання 3 з 22');
  assert.equal(questionCounterLabel({index: 0, total: 1, finite: true, mode: 'mistakes'}), 'Завдання 1 з 1');
  assert.equal(questionCounterLabel({index: 4, total: 300, finite: false, mode: 'learn'}), 'Завдання 5');
  assert.equal(questionCounterLabel({index: 0, total: 5, finite: true, mode: 'flashcards', flashcard: true}), 'Картка 1 з 5');
  // Adaptive sessions grow while you answer: «1 з 3» would be a false end.
  assert.equal(questionCounterLabel({index: 0, total: 3, finite: true, mode: 'zeroRoute'}), 'Завдання 1');
  assert.equal(questionCounterLabel({index: 0, total: 5, finite: true, mode: 'weakOnly'}), 'Завдання 1');
});

test('after a checked answer the button never says «Пропустити» and names the end of a set', () => {
  assert.equal(nextAfterAnswerLabel({mode: 'exam', finite: true, isLast: false}), 'Наступне завдання →');
  assert.equal(nextAfterAnswerLabel({mode: 'exam', finite: true, isLast: true}), 'Завершити варіант →');
  assert.equal(nextAfterAnswerLabel({mode: 'topicQuiz', finite: true, isLast: true}), 'Показати результат →');
  assert.equal(nextAfterAnswerLabel({mode: 'mistakes', finite: true, isLast: true}), 'Завершити добірку →');
  assert.equal(nextAfterAnswerLabel({mode: 'learn', finite: false, isLast: true}), 'Наступне завдання →');
  assert.equal(nextAfterAnswerLabel({mode: 'zeroRoute', finite: true, isLast: true}), 'Наступне завдання →');
});

test('task counts agree with the number', () => {
  assert.equal(taskCountLabel(22), '22 завдання');
  assert.equal(taskCountLabel(30), '30 завдань');
  assert.equal(taskCountLabel(21), '21 завдання');
  assert.equal(taskCountLabel(11), '11 завдань');
});

test('planner minutes are whole numbers without an English decimal point', () => {
  assert.equal(planMinutes(18.8), '19');
  assert.equal(planMinutes(10.5), '11');
  assert.equal(planMinutes(0.3), 'менше 1');
  assert.equal(planMinutes(20), '20');
  assert.equal(planMinutes(0), '0');
  assert.equal(planMinutes(Number.NaN), '0');
});

test('search announces how many results were found', () => {
  assert.equal(searchCountText(34, 'дроби', pluralUk), 'Знайдено 34 результати.');
  assert.equal(searchCountText(1, 'кома', pluralUk), 'Знайдено 1 результат.');
  assert.equal(searchCountText(0, 'ыыы', pluralUk), 'Нічого не знайдено.');
  assert.equal(searchCountText(0, '  ', pluralUk), '');
});

test('short feedback never ends inside a formula', () => {
  assert.equal(shortExplanation('Коротко.'), 'Коротко.');
  const long = `${'а'.repeat(390)} $\\dfrac{15}{20}$ кінець`;
  const cut = shortExplanation(long);
  assert.equal((cut.match(/\$/g) || []).length % 2, 0);
  assert.ok(cut.endsWith('…'));
  assert.ok(cut.length <= 401);
});
