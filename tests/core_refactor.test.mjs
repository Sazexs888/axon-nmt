// Regression tests for the core refactor (app/core/*, app/recommenders.js).
import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {acceptedShortAnswers, canonicalAnswer, filterErrorLog, latestWrongQuestionIds, aggregateMistakes,
  pluralUk, replayAttempts, scoreAnswer, bktParamsFrom} from '../app/model.js';
import {dashboardRecommendations, masteryReviewStatus, researchGraphActivation, researchRecommendations} from '../app/recommenders.js';

const params = bktParamsFrom(JSON.parse(readFileSync(new URL('../data/seed_content.json', import.meta.url))));
const DAY = 86400000;

test('an unanswered single-choice item never matches key 0', () => {
  const q = {type: 'single_choice', choices: ['a', 'b'], answer: 0};
  for (const empty of [null, undefined, '', [], {}]) assert.equal(scoreAnswer(q, empty).correct, false, String(empty));
  assert.equal(scoreAnswer(q, 0).correct, true);
  assert.equal(scoreAnswer(q, '0').correct, true);
  assert.equal(scoreAnswer(q, 5).correct, false);
});

test('short answers without `answer` are scored and displayed from accepted spellings', () => {
  const q = {type: 'short_answer', accepted_answers: ['1,6', '1.6'], answer_value: '1,6'};
  assert.deepEqual(acceptedShortAnswers(q), ['1.6']);
  assert.equal(canonicalAnswer(q), '1,6');
  assert.equal(scoreAnswer(q, '1,6').correct, true);
  assert.equal(scoreAnswer(q, ' 1.60 ').correct, true);
  assert.equal(scoreAnswer(q, '').correct, false);
  assert.equal(scoreAnswer({type: 'short_answer', answer: '−2'}, '-2').correct, true);
  assert.equal(scoreAnswer({type: 'short_answer', answer: '1 000,5'}, '1000.5').correct, true);
});

test('authoring aliases from external packs are scored like their canonical types', () => {
  const multi = {type: 'multi3', choices: 'abcdefg'.split(''), answer: [1, 4, 6], select: 3};
  assert.deepEqual(scoreAnswer(multi, [6, 1, 4]), {score: 3, max: 3, correct: true});
  assert.equal(scoreAnswer(multi, [1, 1, 4]).score, 0);
  assert.equal(scoreAnswer({type: 'short', answer: '7'}, '7').correct, true);
});

test('the error-log clear marker hides exactly the entries made before it', () => {
  const rows = [{question: 'a', correct: false, timestamp: 0}, {question: 'b', correct: false, timestamp: 100},
    {question: 'c', correct: false, timestamp: 200}];
  assert.deepEqual(filterErrorLog(rows).map(r => r.question), ['a', 'b', 'c']);
  assert.deepEqual(filterErrorLog(rows, {clearedAt: 100}).map(r => r.question), ['c']);
  assert.deepEqual(latestWrongQuestionIds(rows, 100), ['c']);
  assert.equal(aggregateMistakes(rows, 1000, 100)[0].total, 1);
});

test('mastery replay is chronological whatever the stored order', () => {
  const newestFirst = [{topic: 't', correct: true, timestamp: 3}, {topic: 't', correct: false, timestamp: 2}, {topic: 't', correct: false, timestamp: 1}];
  const shuffled = [newestFirst[1], newestFirst[0], newestFirst[2]];
  assert.deepEqual(replayAttempts(shuffled, params), replayAttempts(newestFirst, params));
});

test('reviews are spaced in real time: a burst of answers stays at 3 days, due reviews move to 7 and 14', () => {
  const now = Date.UTC(2026, 10, 7);
  const burst = Array.from({length: 6}, (_, i) => ({topic: 'x', correct: true, mode: 'learn', timestamp: now + i * 60000}));
  assert.equal(masteryReviewStatus(burst, 'x', {p: .99, n: 6}, now).intervalDays, 3);
  const spaced = [0, 1, 2].map(i => ({topic: 'x', correct: true, mode: 'learn', timestamp: now + i * 60000}));
  spaced.push({topic: 'x', correct: true, mode: 'learn', timestamp: now + 3 * DAY + 120000});
  spaced.push({topic: 'x', correct: true, mode: 'learn', timestamp: now + 11 * DAY});
  const status = masteryReviewStatus(spaced, 'x', {p: .99, n: 5}, now + 12 * DAY);
  assert.deepEqual(status, {mastered: true, due: false, dueAt: now + 25 * DAY, intervalDays: 14});
  const wrongAfter = [...spaced, {topic: 'x', correct: false, mode: 'learn', timestamp: now + 26 * DAY}];
  assert.equal(masteryReviewStatus(wrongAfter, 'x', {p: .9, n: 6}, now + 27 * DAY).mastered, false);
});

// Reference: the previous path-enumerating propagation, kept to prove the BFS is exact.
function referenceActivation(topics, attempts, nowMs) {
  const byId = new Map(topics.map(t => [t.id, t])); const wrong = new Map();
  for (const a of attempts) if (a.correct === false && nowMs - a.timestamp >= 0 && nowMs - a.timestamp <= 30 * DAY) wrong.set(a.topic, (wrong.get(a.topic) || 0) + 1);
  const activation = new Map();
  for (const [child, count] of wrong) {
    if (!byId.has(child)) continue;
    const queue = [[child, Math.min(1, count / 2), 0, new Set([child])]];
    while (queue.length) {
      const [node, signal, depth, path] = queue.shift();
      if (depth >= 8) continue;
      for (const parent of byId.get(node)?.requires || []) {
        if (!byId.has(parent) || path.has(parent)) continue;
        const propagated = signal * 0.68;
        activation.set(parent, Math.max(activation.get(parent) || 0, propagated));
        queue.push([parent, propagated, depth + 1, new Set([...path, parent])]);
      }
    }
  }
  return activation;
}

test('graph activation (BFS) equals exhaustive path enumeration on random graphs', () => {
  let seed = 7;
  const random = () => (seed = (seed * 1103515245 + 12345) % 2147483648) / 2147483648;
  for (let round = 0; round < 60; round++) {
    const n = 4 + Math.floor(random() * 8);
    const topics = Array.from({length: n}, (_, i) => ({id: `t${i}`, requires: Array.from({length: i}, (_, j) => `t${j}`).filter(() => random() < 0.35)}));
    const now = 10 * DAY;
    const attempts = Array.from({length: 12}, (_, i) => ({id: String(i), topic: `t${Math.floor(random() * n)}`, correct: random() < 0.4, mode: 'learn', timestamp: now - Math.floor(random() * 40) * DAY}));
    const expected = referenceActivation(topics, attempts, now);
    const actual = researchGraphActivation(topics, attempts, now);
    assert.deepEqual([...actual.keys()].sort(), [...expected.keys()].sort(), `round ${round}`);
    for (const [id, value] of expected) assert.ok(Math.abs(actual.get(id) - value) < 1e-12, `round ${round} ${id}`);
  }
});

test('home cards use correct Ukrainian plurals and a chronological replay', () => {
  const now = Date.UTC(2026, 10, 7);
  const topics = [{id: 'a', title: 'A', requires: []}];
  const attempts = Array.from({length: 5}, (_, i) => ({id: String(i), topic: 'a', correct: i % 2 === 0, mode: 'learn', timestamp: now - 40 * DAY + i}));
  const [card] = dashboardRecommendations('bkt', topics, attempts, params, now, 1);
  assert.equal(card.confidence.text, '5 спроб');
  assert.match(card.reason, /^5 спроб · остання/);
  assert.equal(pluralUk(21, ['помилка', 'помилки', 'помилок']), 'помилка');
  const shuffled = [attempts[3], attempts[0], attempts[4], attempts[1], attempts[2]];
  assert.deepEqual(dashboardRecommendations('bkt', topics, shuffled, params, now, 1), [card]);
  assert.deepEqual(researchRecommendations('bkt', topics, shuffled, params, now, 1), ['a']);
});

test('card-game sampling depends on the text seed (options differ between cards)', async () => {
  const {deterministicSample, dailyChallengeCards} = await import('../app/card_games.js');
  const items = Array.from({length: 12}, (_, i) => i);
  const orders = new Set(['a', 'b', 'c', 'd', 'e'].map(seed => deterministicSample(items, `cloze:${seed}`, 12).join(',')));
  assert.ok(orders.size >= 4);
  assert.deepEqual(deterministicSample(items, 'same', 5), deterministicSample(items, 'same', 5));
  assert.deepEqual(dailyChallengeCards(items, '2026-11-14', 5), dailyChallengeCards(items, '2026-11-14', 5));
});

test('placement covers unprobed topics before drilling a probed one', async () => {
  const {choosePlacementQuestion} = await import('../app/placement.js');
  const skills = [{id: 'a', topic: 'A', requires: []}, {id: 'b', topic: 'B', requires: []}, {id: 'c', topic: 'A', requires: ['a']}];
  const questions = [{id: 'qa1', topic: 'A', skills: ['a', 'c']}, {id: 'qa2', topic: 'A', skills: ['a', 'c']}, {id: 'qb', topic: 'B', skills: ['b']}];
  const states = new Map();
  assert.equal(choosePlacementQuestion(questions, skills, states, params).id, 'qa1');
  assert.equal(choosePlacementQuestion(questions, skills, states, params, ['qa1'], {probedTopics: new Set(['A'])}).id, 'qb');
  assert.equal(choosePlacementQuestion(questions, skills, states, params, ['qa1', 'qb'], {probedTopics: new Set(['A', 'B'])}).id, 'qa2');
});

test('search: one- and two-letter words match whole tokens only', async () => {
  const {searchLearning} = await import('../app/model.js');
  const content = {subjects: [{id: 'math', title: 'Математика', topics: [{id: 't', title: 'Нерівності', lesson: {summary: ['x < 3 означає, що x менший за три']}}], questions: [
    {id: 'q1', topic: 't', prompt: 'Розв’яжіть нерівність x < 3'}, {id: 'q2', topic: 't', prompt: 'Знайдіть максимум функції'}]}], cards: []};
  const ids = searchLearning(content, 'x < 3').map(r => r.question || r.topic);
  assert.ok(ids.includes('q1'));
  assert.ok(!ids.includes('q2'), 'the letter x inside «максимум» must not match');
  assert.deepEqual(searchLearning(content, '<'), []);
});

test('planner stops on the exam date and rejects nonsense minutes', async () => {
  const {weeklyPlan} = await import('../app/model.js');
  const topics = [{id: 'a', subjectId: 'math'}, {id: 'b', subjectId: 'math'}];
  const plan = weeklyPlan(topics, {}, [], 30, 6, {today: '2026-11-15T10:00:00', examDate: '2026-11-18'});
  assert.deepEqual(plan.map(d => Boolean(d.examDay)), [false, false, false, true, false, false, false], 'the exam day is its own state');
  assert.deepEqual(plan.map(d => Boolean(d.afterExam)), [false, false, false, false, true, true, true]);
  assert.equal(plan.reduce((n, d) => n + d.reviewCards, 0), 6, 'due cards are spread over the study days only');
  assert.equal(weeklyPlan(topics, {}, [], -30)[0].minutes, 20);
  assert.equal(weeklyPlan(topics, {}, [], 'abc')[0].minutes, 20);
});

test('vocabulary cloze finds regular inflected forms', async () => {
  const {findWordForm} = await import('../app/card_games.js');
  const cut = (s, w) => { const m = findWordForm(s, w); return m && s.slice(m.index, m.index + m.length); };
  assert.equal(cut('Prices increased last year.', 'increase'), 'increased');
  assert.equal(cut('She develops apps.', 'develop'), 'develops');
  assert.equal(cut('He is deciding now.', 'decide'), 'deciding');
  assert.equal(cut('She studies hard.', 'study'), 'studies');
  assert.equal(cut('They stopped.', 'stop'), 'stopped');
  assert.equal(cut('Restart the app.', 'start'), null);
});

test('live mastery update equals replay after reload (skills and hint weighting included)', async () => {
  const {applyAttempt, replayAttempts: replay, ASSISTED_CORRECT_WEIGHT} = await import('../app/model.js');
  const attempts = [
    {topic: 't', skills: ['s1', 's2'], correct: true, assisted: false, timestamp: 1},
    {topic: 't', skills: ['s1'], correct: false, assisted: false, timestamp: 2},
    {topic: 't', skills: ['s2'], correct: true, assisted: true, timestamp: 3},
  ];
  const live = {};
  for (const a of attempts) applyAttempt(live, a, params);
  assert.deepEqual(replay([...attempts].reverse(), params), live);
  assert.equal(live.s1.n, 2);
  assert.equal(live.s2.n, 2);
  const unaided = applyAttempt({}, {topic: 'x', correct: true}, params).x.p;
  const helped = applyAttempt({}, {topic: 'x', correct: true, assisted: true}, params).x.p;
  assert.ok(helped < unaided && helped > params.p_init);
  assert.ok(Math.abs(helped - (params.p_init * (1 - ASSISTED_CORRECT_WEIGHT) + unaided * ASSISTED_CORRECT_WEIGHT)) < 1e-12);
});

test('history sequence follows НМТ-2026 scoring: 3 / 2 (both ends) / 1 (one end) / 0', () => {
  const q = {type: 'ordering', items: ['a', 'b', 'c', 'd'], answer: [2, 1, 3, 0], subjectId: 'history'};
  assert.deepEqual([[2, 1, 3, 0], [2, 3, 1, 0], [2, 0, 1, 3], [0, 1, 2, 3]].map(r => scoreAnswer(q, r).score), [3, 2, 1, 0]);
  assert.equal(scoreAnswer(q, null).max, 3);
  assert.equal(scoreAnswer({...q, subjectId: 'math'}, [2, 1, 3, 0]).max, 4, 'other subjects keep all-or-nothing');
});
