import test from 'node:test';
import assert from 'node:assert/strict';
import {buildTelemetrySummary} from '../app/telemetry.js';
import {nextAuthDelayMs} from '../app/email_auth.js';

test('nextAuthDelayMs enforces progressive anti-brute-force cooldowns', () => {
  assert.equal(nextAuthDelayMs(0), 0);
  assert.equal(nextAuthDelayMs(1), 2000);
  assert.equal(nextAuthDelayMs(2), 5000);
  assert.equal(nextAuthDelayMs(3), 15000);
  assert.equal(nextAuthDelayMs(4), 30000);
  assert.equal(nextAuthDelayMs(10), 60000);
});

test('buildTelemetrySummary aggregates 4 subjects, vocab counts, and last NMT 200 score without private keys', () => {
  const state = {
    minutes: 42,
    streak: 3,
    attempts: [
      {subjectId: 'math', correct: true},
      {subjectId: 'math', correct: false},
      {subjectId: 'english', correct: true},
      {subjectId: 'ukrainian', correct: true},
      {subjectId: 'history', correct: false},
    ],
    vocabMastery: {
      w1: {status: 'known'},
      w2: {status: 'known'},
      w3: {status: 'unknown'},
    },
    examHistory: [
      {subjectId: 'english', score: 24, maxScore: 32},
    ],
  };

  const summary = buildTelemetrySummary(state);
  assert.equal(summary.attemptsTotal, 5);
  assert.equal(summary.correctTotal, 3);
  assert.equal(summary.accuracyPct, 60);
  assert.equal(summary.minutes, 42);
  assert.equal(summary.streak, 3);
  assert.deepEqual(summary.subjects.math, {attempts: 2, correct: 1});
  assert.deepEqual(summary.subjects.english, {attempts: 1, correct: 1});
  assert.deepEqual(summary.vocab, {known: 2, unknown: 1});
  assert.deepEqual(summary.lastExam, {subjectId: 'english', raw: 24, total: 32, score200: 159, passed: true});
});
