import test from 'node:test';
import assert from 'node:assert/strict';
import {
  canonicalVocabKey,
  filterVocabWords,
  normalizeVocabMastery,
  recordVocabOutcome,
  setVocabStatus,
  summarizeVocabMastery,
} from '../app/vocab_mastery.js';

test('vocab_mastery: unknown -> 2 correct answers graduate to known', () => {
  const map = {};
  const r1 = recordVocabOutcome(map, 'eng-vocab-1', 'unknown', 100, 10);
  assert.equal(r1.status, 'unknown');
  assert.equal(r1.streak, 0);
  assert.equal(r1.graduated, false);
  assert.ok(r1.dueAfter >= 60 && r1.dueAfter <= 110);

  const r2 = recordVocabOutcome(map, 'reverse:eng-vocab-1', 'known', 200);
  assert.equal(r2.key, 'eng-vocab-1');
  assert.equal(r2.status, 'unknown');
  assert.equal(r2.streak, 1);
  assert.equal(r2.graduated, false);

  const r3 = recordVocabOutcome(map, 'eng-vocab-1', 'known', 300);
  assert.equal(r3.status, 'known');
  assert.equal(r3.streak, 2);
  assert.equal(r3.graduated, true);
});

test('vocab_mastery: wrong answer resets streak in unknown', () => {
  const map = {};
  recordVocabOutcome(map, 'eng-vocab-2', 'unknown');
  recordVocabOutcome(map, 'eng-vocab-2', 'known');
  assert.equal(map['eng-vocab-2'].streak, 1);

  const r = recordVocabOutcome(map, 'eng-vocab-2', 'unknown');
  assert.equal(r.status, 'unknown');
  assert.equal(r.streak, 0);
});

test('vocab_mastery: summarize and filter words by list, level, and query', () => {
  const cards = [
    {id: 'eng-vocab-1', familyId: 'eng-vocab-1', vocabWord: true, vocabLevel: 'A2', vocabTopic: 'travel', front: 'ticket', back: 'квиток'},
    {id: 'reverse:eng-vocab-1', familyId: 'eng-vocab-1', reverse: true, vocabWord: true, vocabLevel: 'A2', vocabTopic: 'travel', front: 'квиток', back: 'ticket'},
    {id: 'eng-vocab-2', familyId: 'eng-vocab-2', vocabWord: true, vocabLevel: 'B1', vocabTopic: 'science', front: 'primary', back: 'первинний'},
    {id: 'eng-vocab-3', familyId: 'eng-vocab-3', vocabWord: true, vocabLevel: 'B2', vocabTopic: 'society', front: 'coherent', back: 'послідовний'},
  ];
  const map = {};
  setVocabStatus(map, 'eng-vocab-1', 'known');
  setVocabStatus(map, 'eng-vocab-2', 'unknown');

  const summary = summarizeVocabMastery(cards, map);
  assert.deepEqual(summary, {total: 3, knownCount: 1, unknownCount: 1, unseenCount: 1});

  assert.equal(filterVocabWords(cards, map, {list: 'known'}).length, 1);
  assert.equal(filterVocabWords(cards, map, {list: 'unknown'})[0].front, 'primary');
  assert.equal(filterVocabWords(cards, map, {list: 'unseen', level: 'B2'}).length, 1);
  assert.equal(filterVocabWords(cards, map, {query: 'квит'})[0].front, 'ticket');
  assert.equal(canonicalVocabKey('reverse:eng-vocab-9'), 'eng-vocab-9');
  assert.equal(normalizeVocabMastery(map)['eng-vocab-1'].status, 'known');
});
