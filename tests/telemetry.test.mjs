import test from 'node:test';
import assert from 'node:assert/strict';
import {buildTelemetrySummary, pushTelemetrySnapshot} from '../app/telemetry.js';
import {renderCloudTable} from '../app/teacher/teacher_cloud.js';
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

test('pushTelemetrySnapshot sends only anonymous participantId, classCode, and summary without p_display_name', async () => {
  let sentBody = null;
  const fakeFetch = async (_url, opts) => {
    sentBody = JSON.parse(opts.body);
    return {ok: true};
  };
  const state = {
    participantId: 'anon-student-1234',
    profile: {name: 'Оля Іваненко', classCode: '11-A', avatarColor: 'violet', customAccent: '#ff0000'},
    attempts: [{subjectId: 'math', correct: true}],
    vocabMastery: {},
    examHistory: [],
  };
  const res = await pushTelemetrySnapshot(state, {fetchImpl: fakeFetch});
  assert.equal(res.ok, true);
  assert.equal(sentBody.p_student_id, 'anon-student-1234');
  assert.equal(sentBody.p_class_code, '11-A');
  assert.equal('p_display_name' in sentBody, false);
  // Changed 02.12.2026 (security audit MED-1): the body also carries the per-device write token.
  assert.deepEqual(Object.keys(sentBody).sort(), ['p_class_code', 'p_student_id', 'p_summary', 'p_token']);
  assert.match(sentBody.p_token, /^[0-9a-f]{64}$/);
});

test('pushTelemetrySnapshot sends nothing until the student joins a class (security audit MED-2)', async () => {
  let calls = 0;
  const fakeFetch = async () => { calls++; return {ok: true}; };
  const store = new Map();
  const storage = {getItem: k => store.get(k) ?? null, setItem: (k, v) => store.set(k, v)};
  const state = {participantId: 'anon-xyz-12345', attempts: [], profile: {name: 'Оля', classCode: ''}};
  const res = await pushTelemetrySnapshot(state, {fetchImpl: fakeFetch, storage});
  assert.equal(res.reason, 'no_class');
  assert.equal(calls, 0);
});

test('telemetry write token is stable per device and random across devices', async () => {
  const {telemetryToken} = await import('../app/telemetry.js');
  const mk = () => { const s = new Map(); return {getItem: k => s.get(k) ?? null, setItem: (k, v) => s.set(k, v)}; };
  const a = mk(), b = mk();
  assert.equal(telemetryToken(a), telemetryToken(a));
  assert.notEqual(telemetryToken(a), telemetryToken(b));
});

test('renderCloudTable renders anonymous student_id via textContent without display_name', () => {
  const makeEl = tag => ({
    tag,
    textContent: '',
    hidden: false,
    disabled: false,
    children: [],
    append(...nodes) { this.children.push(...nodes); },
    appendChild(node) { this.children.push(node); },
    replaceChildren() { this.children = []; },
  });
  const tbody = makeEl('tbody');
  const wrap = makeEl('div');
  const csvBtn = makeEl('button');
  const fakeDoc = {
    createElement: tag => makeEl(tag),
    getElementById: id => ({'teacher-cloud-tbody': tbody, 'teacher-cloud-table-wrap': wrap, 'teacher-cloud-csv': csvBtn}[id] || null),
  };
  renderCloudTable([{student_id: 'anon-42', display_name: 'Secret Name', class_code: '11-B', summary: {attemptsTotal: 5, accuracyPct: 80}}], fakeDoc);
  assert.equal(wrap.hidden, false);
  assert.equal(tbody.children.length, 1);
  assert.equal(tbody.children[0].children[0].textContent, 'anon-42');
});
