import test from 'node:test';
import assert from 'node:assert/strict';
import {wrongChoiceReason} from '../app/core/scoring.js';

test('wrong option reason comes from the item, never invented', () => {
  const q = {type: 'single_choice', choices: ['7', '6', '5', '4'], answer: 2,
    detailed_explanation: {distractor_notes: {'0': 'Додано 1 замість віднімання.', '1': 'Лише добуток 3·2.'}}};
  assert.equal(wrongChoiceReason(q, 0), 'Додано 1 замість віднімання.');
  assert.equal(wrongChoiceReason(q, 3), '', 'no note for this option → empty, caller shows a general hint');
  const official = {choices: ['А', 'Б'], answer: 1, detailed_explanation: {wrong_options: {'0': 'Інша держава.'}}};
  assert.equal(wrongChoiceReason(official, 0), 'Інша держава.');
  const short = {type: 'short_answer', answer: '12', known_wrong_values: [{value: '19', note_uk: 'Не змінено знак.'}]};
  assert.equal(wrongChoiceReason(short, '19,0'), 'Не змінено знак.');
  assert.equal(wrongChoiceReason(short, '20'), '');
  const legacy = {choices: ['кінь', 'кіт'], answer: 1, wrong_options: ['«кінь» — інша тварина.']};
  assert.equal(wrongChoiceReason(legacy, 0), 'інша тварина.');
});

import {correctAnswerDisplay} from '../app/core/scoring.js';
test('short-answer key kept in answer_value is shown, not «не вибрано»', () => {
  assert.equal(correctAnswerDisplay({type: 'short_answer', answer: null, answer_value: '2,5'}), '2,5');
  assert.equal(correctAnswerDisplay({type: 'single_choice', choices: ['a', 'b'], answer: 1}), 'b');
});
