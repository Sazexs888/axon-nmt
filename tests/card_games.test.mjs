import test from 'node:test';
import assert from 'node:assert/strict';
import {buildVocabCloze, checkTypedAnswer, dailyChallengeCards, deterministicSample, normalizeTypedAnswer, pairMatchScore, typedAnswerMatches} from '../app/card_games.js';

test('vocabulary cloze hides one target word and draws three unique same-topic distractors', () => {
  const words = ['policy', 'process', 'market', 'nation'].map((word, index) => ({id: `v${index}`, word, front: word, vocabWord: true, vocabTopic: 'education', example_sentence: `The ${word} is useful.`}));
  const item = buildVocabCloze(words[0], words, 'test-seed');
  assert.deepEqual(item.sentence, 'The ________ is useful.');
  assert.equal(item.answer, 'policy');
  assert.equal(item.options.length, 4);
  assert.equal(new Set(item.options).size, 4);
  assert.ok(item.options.includes('policy'));
});

test('typed answers ignore case, surrounding/repeated spaces and apostrophe variant only', () => {
  assert.equal(typedAnswerMatches("п'ять", ' П’ЯТЬ  '), true);
  assert.equal(typedAnswerMatches('New York', 'new  york'), true);
  assert.equal(typedAnswerMatches('New York; NYC; New York City', 'NYC'), true, 'semicolon-separated accepted forms are supported');
  assert.equal(typedAnswerMatches('New York; NYC', 'Newark'), false);
  assert.equal(typedAnswerMatches('кілька слів', 'кілька інших'), false);
  assert.equal(normalizeTypedAnswer('’'), "'");
});

test('sampling is deterministic, bounded and does not mutate its source', () => {
  const values=[1,2,3,4,5];
  assert.deepEqual(deterministicSample(values, 42, 3), deterministicSample(values, 42, 3));
  assert.equal(dailyChallengeCards(values, '2026-11-07').length, 5);
  assert.deepEqual(values,[1,2,3,4,5]);
});

test('pair scoring accepts only two distinct cards in the same family', () => {
  const cards=[{flashId:'a',familyId:'one'},{flashId:'b',familyId:'one'},{flashId:'c',familyId:'two'}];
  assert.equal(pairMatchScore(cards,['a','b']),true);
  assert.equal(pairMatchScore(cards,['a','c']),false);
  assert.equal(pairMatchScore(cards,['a','a']),false);
});

test('checkTypedAnswer accepts differing inflections/endings and parenthetical variants in vocab quiz', () => {
  assert.deepEqual(checkTypedAnswer('промислові', 'промисловий'), {ok: true, close: false});
  assert.deepEqual(checkTypedAnswer('забороняти', 'заборонити'), {ok: true, close: false});
  assert.deepEqual(checkTypedAnswer('почати (щось)', 'почати'), {ok: true, close: false});
  assert.equal(checkTypedAnswer('будинок', 'машина').ok, false);
});
