// Browser model checks: node --test tests/model.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {spawnSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import {activitySummary, attemptsWord, countedSeconds, MAX_COUNTED_SECONDS, bktParamsFrom, bktUpdate, confidenceLabel, findCycle, replayAttempts} from '../app/model.js';
import {dashboardRecommendations, masteryReviewStatus, predictSkillQuestion, researchRecommendations, updateSkillStates} from '../app/recommenders.js';
import {choosePlacementQuestion, expectedInformationGain, placementPoolIsSufficient, placementShouldStop} from '../app/placement.js';

// Python interpreter for the cross-language checks. On Windows `python3` is the
// Microsoft Store stub (exit 9009), so use the `py` launcher there; PYTHON overrides.
// Changed 25.11.2026 (task 65): only the launcher, assertions are untouched.
const PYTHON = process.env.PYTHON || (process.platform === 'win32' ? 'py' : 'python3');

const fixture = JSON.parse(readFileSync(new URL('./fixtures/bkt_sequence.json', import.meta.url)));
const content = JSON.parse(readFileSync(new URL('../data/seed_content.json', import.meta.url)));
// The only set of BKT numbers: the content file the browser and the API read.
const params = bktParamsFrom(content);
const topics = content.subjects.flatMap(s => s.topics.map(t => ({...t, subjectTitle: s.title})));

test('research recommender variants match Python on the shared synthetic fixture', () => {
  const f = JSON.parse(readFileSync(new URL('./fixtures/recommender_synthetic.json', import.meta.url), 'utf8'));
  assert.equal(f.synthetic, true);
  const attempts = f.attempts.slice(0, -1);
  const variants = ['fixed', 'frequency', 'bkt', 'bkt_graph'];
  const js = Object.fromEntries(variants.map(v => [v, researchRecommendations(v, f.topics, attempts, f.params, f.now_ms)]));
  // fileURLToPath keeps Windows drive letters and Cyrillic paths intact.
  const python = spawnSync(PYTHON,['-c', `import json,sys; from backend.app.recommenders import recommend; f=json.load(open(sys.argv[1])); a=f['attempts'][:-1]; print(json.dumps({v:recommend(v,f['topics'],a,f['params'],f['now_ms']) for v in ['fixed','frequency','bkt','bkt_graph']}))`, fileURLToPath(new URL('./fixtures/recommender_synthetic.json', import.meta.url))], {cwd: fileURLToPath(new URL('..', import.meta.url)), encoding: 'utf8'});
  assert.equal(python.status, 0, python.stderr);
  assert.deepEqual(js, JSON.parse(python.stdout));
  assert.deepEqual(js, {fixed: ['c', 'd', 'a'], frequency: ['b', 'c', 'd'], bkt: ['b', 'c', 'd'], bkt_graph: ['b', 'c', 'd']});
  const activatedTopics = [{id: 'a', requires: []}, {id: 'b', requires: ['a']}, ...'cdefgh'.split('').map(id => ({id, requires: []}))];
  const activatedHistory = [];
  for (const id of 'cdefgh') for (let i = 0; i < 12; i++) activatedHistory.push({id: `${id}${i}`, topic: id, correct: true, mode: 'learn', timestamp: f.now_ms - 1000 - i});
  [true, true, false, false].forEach((correct, i) => activatedHistory.push({id: `b${i}`, topic: 'b', correct, mode: 'learn', timestamp: f.now_ms - 100 + i}));
  assert.ok(researchRecommendations('bkt', activatedTopics, activatedHistory, f.params, f.now_ms, 3).indexOf('a') > researchRecommendations('bkt', activatedTopics, activatedHistory, f.params, f.now_ms, 3).indexOf('b'));
  assert.ok(researchRecommendations('bkt_graph', activatedTopics, activatedHistory, f.params, f.now_ms, 3).indexOf('a') < researchRecommendations('bkt_graph', activatedTopics, activatedHistory, f.params, f.now_ms, 3).indexOf('b'));
});

test('mastered topics leave the top until 3, 7, then 14 day review is due', () => {
  const now = Date.UTC(2026, 10, 7);
  const rows = [0, 1, 2].map(day => ({topic: 'x', correct: true, mode: 'learn', timestamp: now - (2 - day) * 86400000}));
  assert.deepEqual(masteryReviewStatus(rows, 'x', {p: .9, n: 3}, now), {mastered: true, due: false, dueAt: now + 3 * 86400000, intervalDays: 3});
  const reviewed = [...rows, {topic: 'x', correct: true, mode: 'learn', timestamp: now + 3 * 86400000}];
  assert.deepEqual(masteryReviewStatus(reviewed, 'x', {p: .95, n: 4}, now + 8 * 86400000), {mastered: true, due: false, dueAt: now + 10 * 86400000, intervalDays: 7});
  assert.equal(masteryReviewStatus(rows, 'x', {p: .9, n: 3}, now + 4 * 86400000).due, true);
});

test('mastery review does not call a topic mastered after many errors and a short lucky streak', () => {
  const now = Date.UTC(2026, 10, 7);
  const rows = [];
  for (let i = 0; i < 17; i++) rows.push({topic: 'x', correct: false, mode: 'learn', timestamp: now - (22 - i) * 86400000});
  for (let i = 0; i < 5; i++) rows.push({topic: 'x', correct: true, mode: 'learn', timestamp: now - (5 - i) * 86400000});
  assert.equal(masteryReviewStatus(rows, 'x', {p: .99, n: rows.length}, now).mastered, false);
});

test('placement selects the highest expected information gain deterministically and excludes used questions', () => {
  const skills = [
    {id: 'base', requires: []}, {id: 'child', requires: ['base']},
  ];
  const questions = [{id: 'q-child', skills: ['child']}, {id: 'q-base', skills: ['base']}];
  const states = new Map([['base', 0.5], ['child', 0.5]]);
  assert.ok(expectedInformationGain(questions[1], skills, states, params) > expectedInformationGain(questions[0], skills, states, params));
  assert.equal(choosePlacementQuestion(questions, skills, states, params).id, 'q-base');
  assert.equal(choosePlacementQuestion(questions, skills, states, params, ['q-base']).id, 'q-child');
});

test('placement stop conditions enforce minimum evidence, uncertainty threshold and hard limits', () => {
  const skillIds = ['a', 'b'];
  const states = new Map([['a', 0.1], ['b', 0.9]]);
  assert.equal(placementShouldStop(states, skillIds, 7, 0), false);
  assert.equal(placementShouldStop(states, skillIds, 8, 0), true);
  assert.equal(placementShouldStop(new Map([['a', 0.5], ['b', 0.9]]), skillIds, 8, 0), false);
  assert.equal(placementShouldStop(states, skillIds, 15, 0), true);
  assert.equal(placementShouldStop(states, skillIds, 8, 15 * 60 * 1000), true);
});

test('placement refuses to substitute practice questions when the diagnostic pool is too small', () => {
  assert.equal(placementPoolIsSufficient(Array(7).fill({}), [{id: 's'}]), false);
  assert.equal(placementPoolIsSufficient(Array(8).fill({}), []), false);
  assert.equal(placementPoolIsSufficient(Array(8).fill({}), [{id: 's'}]), true);
});

test('skill-level BKT update and graph ranking match Python on a shared synthetic fixture', () => {
  const f = JSON.parse(readFileSync(new URL('./fixtures/skill_graph_synthetic.json', import.meta.url), 'utf8'));
  assert.equal(f.synthetic, true);
  const params = content.models.bkt;
  const predicted = predictSkillQuestion(['math.skill.root_method', 'math.skill.coefficient_reading'], new Map(), params);
  const updated = updateSkillStates(['math.skill.root_method', 'math.skill.coefficient_reading'], new Map(), false,
    'mc.test.root', params, f.misconceptions);
  const js = {
    prediction: Number(predicted.toFixed(12)),
    states: Object.fromEntries([...updated].map(([id, value]) => [id, Number(value.toFixed(12))])),
    ranking: researchRecommendations('bkt_skill_graph', f.topics, f.attempts, params, f.now_ms, 2, f.skills, f.misconceptions),
  };
  const python = spawnSync(PYTHON,['-c', `import json,sys; from backend.app.recommenders import predict_skill_question,update_skill_states,recommend; f=json.load(open(sys.argv[1], encoding='utf-8')); p=json.load(open('data/seed_content.json', encoding='utf-8'))['models']['bkt']; ids=['math.skill.root_method','math.skill.coefficient_reading']; u=update_skill_states(ids,{},False,'mc.test.root',p,f['misconceptions']); print(json.dumps({'prediction':round(predict_skill_question(ids,{},p),12),'states':{k:round(v,12) for k,v in u.items()},'ranking':recommend('bkt_skill_graph',f['topics'],f['attempts'],p,f['now_ms'],2,skill_catalog=f['skills'],misconceptions=f['misconceptions'])},sort_keys=True))`, fileURLToPath(new URL('./fixtures/skill_graph_synthetic.json', import.meta.url))], {cwd: fileURLToPath(new URL('..', import.meta.url)), encoding: 'utf8'});
  assert.equal(python.status, 0, python.stderr);
  assert.deepEqual(js, JSON.parse(python.stdout));
  assert.deepEqual(js.ranking[0], 'math.linear_equations');
});

test('dashboard uses the same ranking as the research module, including activated unseen prerequisites', () => {
  const now = 1_700_000_000_000;
  const graphTopics = [
    {id: 'a', title: 'Base', requires: []}, {id: 'b', title: 'Child', requires: ['a']},
    ...'cdefgh'.split('').map(id => ({id, title: id, requires: []})),
  ];
  const history = [];
  for (const id of 'cdefgh') for (let i = 0; i < 12; i++) history.push({id: `${id}${i}`, topic: id, correct: true, mode: 'learn', timestamp: now - 1000 - i});
  [true, true, false, false].forEach((correct, i) => history.push({id: `b${i}`, topic: 'b', correct, mode: 'learn', timestamp: now - 100 + i}));
  const ids = researchRecommendations('bkt_graph', graphTopics, history, params, now, 3);
  assert.ok(ids.includes('a'), 'unseen prerequisite should be surfaced by graph activation');
  assert.ok(researchRecommendations('bkt', graphTopics, history, params, now, 3).indexOf('a') > researchRecommendations('bkt', graphTopics, history, params, now, 3).indexOf('b'));
  assert.deepEqual(dashboardRecommendations('bkt_graph', graphTopics, history, params, now, 3).map(t => t.id), ids);
  assert.match(dashboardRecommendations('bkt_graph', graphTopics, history, params, now, 3).find(t => t.id === 'a').reason, /ще не перевірена/);
});

test('JS BKT matches the shared Python fixture', () => {
  let p = params.p_init;
  fixture.answers.forEach((correct, i) => { p = bktUpdate(p, correct, params); assert.ok(Math.abs(p - fixture.expected[i]) < 1e-9); });
});

test('activity summary uses local calendar days, ignores future data and starts at zero', () => {
  const now = new Date(2026, 10, 6, 12, 0, 0);
  const at = (day, seconds) => ({timestamp: new Date(2026, 10, day, 10, 0, 0).getTime(), seconds});
  const empty = activitySummary([], now);
  assert.equal(empty.streak, 0);
  assert.equal(empty.todaySeconds, 0);
  assert.equal(empty.weekSeconds.length, 7);
  const summary = activitySummary([at(2, 60), at(4, 90), at(5, 120), at(6, 30), at(7, 999)], now);
  assert.equal(summary.streak, 3);
  assert.equal(summary.todaySeconds, 30);
  assert.equal(summary.weekSeconds.reduce((sum, seconds) => sum + seconds, 0), 300);
  assert.equal(summary.labels.length, 7);
  const expired = activitySummary([at(3, 60)], now);
  assert.equal(expired.streak, 0);
  const today = new Date(2026, 10, 6, 10, 0, 0).getTime();
  const damaged = activitySummary([
    {timestamp: today, seconds: Infinity}, {timestamp: today, seconds: 'not-a-number'},
    {timestamp: today, seconds: -10}, {timestamp: today, seconds: Number.MAX_SAFE_INTEGER},
    {timestamp: today, seconds: 10},
  ], now);
  // Claude 2026-11-19: одна відповідь тепер дає щонайбільше 10 хв (MAX_COUNTED_SECONDS), тож
  // пошкоджене MAX_SAFE_INTEGER рахується як 600 с, а не насичує суму; перевірка скінченності лишається.
  assert.equal(damaged.todaySeconds, MAX_COUNTED_SECONDS + 10);
  assert.ok(damaged.weekSeconds.every(Number.isFinite));
});

test('a task left open while the learner is away adds at most ten minutes of study time', () => {
  assert.equal(countedSeconds(45), 45);
  assert.equal(countedSeconds(3 * 3600), MAX_COUNTED_SECONDS);
  assert.equal(countedSeconds(-5), 0);
  assert.equal(countedSeconds('x'), 0);
  assert.equal(countedSeconds(Infinity), 0);
  const now = new Date(2026, 10, 6, 12, 0, 0);
  const at = seconds => ({timestamp: new Date(2026, 10, 6, 10, 0, 0).getTime(), seconds});
  assert.equal(activitySummary([at(13000), at(40)], now).todaySeconds, MAX_COUNTED_SECONDS + 40);
});

test('flashcard study events contribute to activity streak and daily study time without entering BKT attempts', async () => {
  const now = new Date(2026, 10, 8, 12, 0, 0);
  const yesterday = new Date(2026, 10, 7, 12, 0, 0);
  const summary = activitySummary([], now, [
    {timestamp: yesterday.getTime(), seconds: 35, kind: 'flashcard'},
    {timestamp: now.getTime(), seconds: 65, kind: 'flashcard'},
  ]);
  assert.equal(summary.streak, 2);
  assert.equal(summary.todaySeconds, 65);
  assert.equal(summary.weekSeconds.reduce((sum, seconds) => sum + seconds, 0), 100);
});

test('fixture is tied to the content BKT version and holds no second copy of numbers', () => {
  assert.equal(params.version, fixture.bkt_version);
  assert.equal(fixture.params, undefined);
});

test('missing BKT parameters are an explicit error, not a silent fallback', () => {
  const broken = structuredClone(content);
  delete broken.models.bkt.slip;
  assert.throws(() => bktParamsFrom(broken), /slip/);
  assert.throws(() => bktParamsFrom({}), /models\.bkt/);
  assert.throws(() => bktUpdate(0.5, true), /BKT/);
  assert.throws(() => replayAttempts([], undefined), /BKT/);
});

test('seed graph is acyclic and cycles are found', () => {
  assert.equal(findCycle(topics), null);
  assert.deepEqual(findCycle([{id: 'a', requires: ['b']}, {id: 'b', requires: ['a']}]), ['a', 'b', 'a']);
});

test('replay produces observation counts', () => {
  const now = Date.now();
  const state = replayAttempts([{topic: 'x', correct: true, timestamp: now}, {topic: 'x', correct: false, timestamp: now - 1}], params);
  assert.equal(state.x.n, 2);
  assert.equal(confidenceLabel(0).level, 'none');
});

test('labels show the observed count as a preliminary estimate, never as confidence', () => {
  assert.equal(confidenceLabel(0).text, 'ще немає спроб');
  assert.equal(confidenceLabel(1).text, '1 спроба · попередня оцінка');
  assert.equal(confidenceLabel(2).text, '2 спроби · попередня оцінка');
  for (const n of [3, 6, 20, 200]) assert.match(confidenceLabel(n).text, /попередня оцінка/);
  for (const n of [0, 1, 3, 6, 50]) assert.doesNotMatch(confidenceLabel(n).text, /достатньо|впевнен/);
  assert.deepEqual([1, 2, 5, 11, 12, 21, 22, 25].map(attemptsWord), ['спроба', 'спроби', 'спроб', 'спроб', 'спроб', 'спроба', 'спроби', 'спроб']);
});

test('research recommender elevates an activated prerequisite with a hedged explanation', () => {
  const now = Date.now();
  const attempts = [1, 2].map(i => ({topic: 'math.functions', correct: false, timestamp: now - i}));
  const ids = researchRecommendations('bkt_graph', topics, attempts.map((a, i) => ({...a, id: String(i), mode: 'learn'})), params, now, 5);
  assert.ok(ids.includes('math.linear_equations'), 'prerequisite should be recommended');
});

// ---------- stage 2: diagnostics, hypotheses, error log ----------
import {filterErrorLog, latestWrongQuestionIds, randomSample, openHypothesis, planDiagnostic, resolveHypothesis} from '../app/model.js';
const questions = content.subjects.flatMap(s => s.questions);

test('wrong answer in a topic with a prerequisite proposes a question from that prerequisite', () => {
  const plan = planDiagnostic('math.functions', topics, questions);
  assert.equal(plan.kind, 'diagnostic');
  assert.equal(plan.prerequisite.id, 'math.linear_equations');
  assert.equal(plan.question.topic, 'math.linear_equations');
});

test('no prerequisite → no hypothesis; prerequisite without questions → no invented task', () => {
  assert.equal(planDiagnostic('hist.chronology', topics, questions).kind, 'none');
  const plan = planDiagnostic('math.solids', topics, questions.filter(q => q.topic !== 'math.geometry')); // synthetic empty prerequisite pool
  assert.equal(plan.kind, 'insufficient');
  assert.deepEqual(plan.prerequisites.map(t => t.id), ['math.geometry']);
});

test('diagnostic picks the least recently answered question of the prerequisite', () => {
  const now = Date.now();
  // synthetic: two diagnostic questions in the prerequisite topic
  const pool = [{id: 'd1', topic: 'hist.chronology', purposes: ['diagnostic']}, {id: 'd2', topic: 'hist.chronology', purposes: ['diagnostic']}];
  const attempts = [{question: 'd1', timestamp: now}, {question: 'd2', timestamp: now - 1000}];
  assert.equal(planDiagnostic('hist.causes', topics, pool, attempts).question.id, 'd2');
  assert.equal(planDiagnostic('hist.causes', topics, pool, [{question: 'd2', timestamp: now}]).question.id, 'd1');
});

test('hypotheses require two distinct checks and abstain on conflicting evidence', () => {
  const first = openHypothesis([], {topic: 'a', prerequisite: 'b', question: 'q', triggerAttempt: 't1'}, 1);
  assert.equal(first.created, true);
  const again = openHypothesis([first.hypothesis], {topic: 'a', prerequisite: 'b', question: 'q', triggerAttempt: 't2'}, 2);
  assert.equal(again.created, false);
  assert.equal(again.hypothesis.triggerAttempt, 't1');
  const attempts = Object.freeze([Object.freeze({id: 't1', correct: false})]);
  const one = resolveHypothesis(first.hypothesis, {question: 'd1', correct: false, attemptId: 'a1'}, 3);
  assert.equal(one.status, 'open');
  assert.equal(one.evidence.length, 1);
  assert.equal(resolveHypothesis(one, {question: 'd2', correct: false, attemptId: 'a2'}, 5).status, 'supported');
  assert.equal(resolveHypothesis(one, {question: 'd2', correct: true, attemptId: 'a2'}, 5).status, 'inconclusive');
  assert.equal(resolveHypothesis(one, {question: 'd2', correct: true, attemptId: 'a2'}, 5).evidence.length, 2);
  assert.equal(first.hypothesis.status, 'open', 'original object is not mutated');
  assert.equal(attempts[0].correct, false);
});

test('error log filters by subject, topic, period, type and the clear mark', () => {
  const now = new Date(2026, 10, 5, 15).getTime();
  const log = [
    {id: '1', subject: 'math', topic: 'math.functions', correct: false, errorType: 'A', errorTypeId: 'math.calc', timestamp: now - 1000},
    {id: '2', subject: 'math', topic: 'math.functions', correct: true, errorType: 'Правильно', timestamp: now - 900},
    {id: '3', subject: 'history', topic: 'hist.chronology', correct: false, errorType: 'B', timestamp: now - 3 * 86400000},
    {id: '4', subject: 'math', topic: 'math.linear_equations', correct: false, errorType: 'A', timestamp: now - 30 * 86400000},
  ];
  const ids = f => filterErrorLog(log, f, now).map(a => a.id);
  assert.deepEqual(ids({}), ['1', '3', '4']);
  assert.deepEqual(ids({subject: 'math'}), ['1', '4']);
  assert.deepEqual(ids({topic: 'hist.chronology'}), ['3']);
  assert.deepEqual(ids({period: 'today'}), ['1']);
  assert.deepEqual(ids({period: '7d'}), ['1', '3']);
  assert.deepEqual(ids({errorType: 'A'}), ['1', '4']);
  assert.deepEqual(ids({errorTypeId: 'math.calc'}), ['1']);
  assert.deepEqual(ids({clearedAt: now - 2000}), ['1']);
});

test('mistake practice uses each question latest result and respects cleared history', () => {
  const attempts = [
    {question: 'q1', correct: false, timestamp: 40},
    {question: 'q2', correct: false, timestamp: 30},
    {question: 'q1', correct: true, timestamp: 20},
    {question: 'q3', correct: false, timestamp: 10},
  ];
  assert.deepEqual(latestWrongQuestionIds(attempts), ['q1', 'q2', 'q3']);
  assert.deepEqual(latestWrongQuestionIds(attempts, 25), ['q1', 'q2']);
  assert.deepEqual(latestWrongQuestionIds([{question: 'q', correct: true, timestamp: 1}]), []);
});

test('random practice sampling is bounded, deterministic with a seeded draw and without replacement', () => {
  const items = Array.from({length: 30}, (_, i) => i);
  let seed = 123;
  const draw = () => { seed = (seed * 16807) % 2147483647; return (seed - 1) / 2147483646; };
  const selected = randomSample(items, 20, draw);
  assert.equal(selected.length, 20);
  assert.equal(new Set(selected).size, 20);
  assert.deepEqual(randomSample([1, 2, 3], 20, () => 0), [2, 3, 1]);
  assert.deepEqual(randomSample([1, 2, 3], -2), []);
});

// ---------- question purposes: each scenario gets only explicitly marked questions ----------
import {PURPOSES, hasPurpose, questionsFor, isEligibleRandomQuestion, attemptAnswerLabel} from '../app/model.js';
const ids = list => list.map(q => q.id).sort();
const lessonChecks = content.subjects.flatMap(s => s.topics).filter(t => t.lesson).map(t => t.lesson.check_question).sort();

test('demo exam contains only exam-marked questions, no lesson checks', () => {
  const exam = questionsFor('exam', questions);
  assert.deepEqual(ids(exam), ['e1', 'e2', 'h1', 'h2', 'm1', 'm2', 'u1', 'u2']);
  for (const q of exam) assert.ok(!hasPurpose(q, 'lesson_check'), q.id);
  for (const id of lessonChecks) assert.ok(!exam.some(q => q.id === id), id);
});

test('practice includes the lesson checks; every lesson check is marked lesson_check', () => {
  const practice = ids(questionsFor('practice', questions));
  for (const id of lessonChecks) assert.ok(practice.includes(id), id);
  assert.deepEqual(ids(questionsFor('lesson_check', questions)), lessonChecks);
  for (const q of questionsFor('lesson_check', questions)) assert.ok(!hasPurpose(q, 'diagnostic'), q.id);
});

test('diagnostics use only diagnostic-marked questions', () => {
  const diag = ids(questionsFor('diagnostic', questions));
  assert.ok(!diag.includes('h3'), 'lesson check h3 is not a diagnostic');
  assert.equal(planDiagnostic('hist.causes', topics, questions).question.id, 'h1');
  assert.equal(planDiagnostic('hist.causes', topics, questions, [], {prerequisite: 'hist.chronology', evidence: [{question: 'h1'}]}).question.id, 'h4');
  const unmarked = questions.map(q => ['m1', 'm4'].includes(q.id) ? {...q, purposes: ['practice', 'exam']} : q);
  assert.equal(planDiagnostic('math.functions', topics, unmarked).kind, 'insufficient');
});

test('a question without an explicit non-empty purposes array fits no scenario', () => {
  const broken = [{id: 'x'}, {id: 'y', purposes: []}, {id: 'z', purposes: 'practice'}, {id: 'n', purposes: null}];
  for (const q of broken) for (const p of PURPOSES) assert.ok(!hasPurpose(q, p), `${q.id} / ${p}`);
  for (const p of PURPOSES) assert.deepEqual(questionsFor(p, broken), []);
  // and the real content keeps its current counts
  assert.deepEqual(PURPOSES.map(p => questionsFor(p, questions).length), [181, 39, 53, 8]);
});

test('random practice excludes exam and lesson-check items; legacy answer indexes are never reconstructed', () => {
  const sample = [
    {id: 'ordinary', purposes: ['practice']},
    {id: 'exam', purposes: ['practice', 'exam']},
    {id: 'lesson', purposes: ['practice', 'lesson_check']},
    {id: 'diagnostic-only', purposes: ['diagnostic']},
  ];
  assert.deepEqual(sample.filter(isEligibleRandomQuestion).map(q => q.id), ['ordinary']);
  assert.equal(attemptAnswerLabel({chosenText: 'old text', chosen: 0}, {choices: ['new text']}), 'old text');
  assert.match(attemptAnswerLabel({chosen: 0}, {choices: ['new text']}), /попередньої версії/);
  assert.match(attemptAnswerLabel({chosen: null}, null), /попередньої версії/);
});

test('responseDisplay formats correct answers for all structured question types', async () => {
  const {responseDisplay} = await import('../app/model.js');
  assert.equal(responseDisplay({type:'short_answer'}, 12), '12');
  assert.equal(responseDisplay({type:'matching',left:['A','B'],right:['1','2']}, {0:'1',1:'0'}), 'A → 2; B → 1');
  assert.equal(responseDisplay({type:'ordering',items:['a','b','c']}, [2,0,1]), 'c → a → b');
  assert.equal(responseDisplay({type:'multiple_choice',choices:['x','y','z']}, [0,2]), 'x; z');
});

test('unsupported recommender variants from imported state are repaired safely', async () => {
  const {normalizeRecommenderVariant} = await import('../app/model.js');
  // Task 69: the fallback is now the default recommender root_frontier (it won all four pre-registered tests in
  // docs/research/root-frontier); before it was bkt_graph. Unknown values must still fall back, known ones stay.
  assert.equal(normalizeRecommenderVariant('bkt_skill_graph'), 'root_frontier');
  assert.equal(normalizeRecommenderVariant('frequency'), 'frequency');
  assert.equal(normalizeRecommenderVariant('bkt_graph'), 'bkt_graph');
});


// ---------- stage 4 audit: two-probe diagnostic checks ----------
import {hypothesisText, normalizeHypotheses} from '../app/model.js';
// app.js was split into modules in task 66; appSource() reads all of them (see tests/app_source.mjs).
import {appSource} from './app_source.mjs';

test('initial mistake only opens the check; two distinct probes give the three outcomes', () => {
  const {hypothesis} = openHypothesis([], {topic: 'math.functions', prerequisite: 'math.linear_equations', question: 'm1', triggerAttempt: 't'}, 1);
  assert.equal(hypothesis.status, 'open');
  assert.deepEqual(hypothesis.evidence, [], 'the triggering mistake is not a probe');
  const run = (a, b) => resolveHypothesis(resolveHypothesis(hypothesis, {question: 'm1', correct: a, attemptId: 'p1'}, 2), {question: 'm4', correct: b, attemptId: 'p2'}, 3);
  assert.equal(run(true, true).status, 'not_supported');
  assert.equal(run(false, false).status, 'supported');
  assert.equal(run(true, false).status, 'inconclusive');
  assert.equal(run(false, true).status, 'inconclusive');
  assert.deepEqual(run(true, false).evidence.map(e => e.question), ['m1', 'm4'], 'two separate evidence records');
});

test('the same question never counts twice and a concluded check does not change', () => {
  const {hypothesis} = openHypothesis([], {topic: 'a', prerequisite: 'b', question: 'q1', triggerAttempt: 't'}, 1);
  const once = resolveHypothesis(hypothesis, {question: 'q1', correct: true, attemptId: 'p1'}, 2);
  assert.equal(resolveHypothesis(once, {question: 'q1', correct: false, attemptId: 'p2'}, 3), once);
  const done = resolveHypothesis(once, {question: 'q2', correct: true, attemptId: 'p2'}, 3);
  assert.equal(resolveHypothesis(done, {question: 'q3', correct: false, attemptId: 'p3'}, 4), done);
});

test('probe 2 is a different question of the same prerequisite, or explicitly insufficient', () => {
  const h = {prerequisite: 'math.linear_equations', evidence: [{question: 'm1'}]};
  assert.equal(planDiagnostic('math.functions', topics, questions, [], h).question.id, 'm4');
  assert.equal(planDiagnostic('math.functions', topics, questions, [], {...h, evidence: [{question: 'm1'}, {question: 'm4'}]}).kind, 'insufficient');
  // eng.reading → eng.vocabulary uses two distinct probes; after both, no third task is invented.
  assert.equal(planDiagnostic('eng.reading', topics, questions, [], {prerequisite: 'eng.vocabulary', evidence: [{question: 'e2'}, {question: 'e5'}]}).kind, 'insufficient');
  // with two prerequisites, probe 2 stays in the hypothesis' prerequisite
  const twoReq = topics.map(t => t.id === 'math.functions' ? {...t, requires: ['math.linear_equations', 'math.geometry']} : t);
  const extra = [...questions, {id: 'g1', topic: 'math.geometry', purposes: ['diagnostic']}];
  assert.equal(planDiagnostic('math.functions', twoReq, extra, [], {prerequisite: 'math.linear_equations', evidence: [{question: 'm1'}, {question: 'm4'}]}).kind, 'insufficient');
});

test('Ukrainian syntax probes use distinct prompts and assess a meaningful relation', () => {
  const u2 = questions.find(q => q.id === 'u2');
  const u4 = questions.find(q => q.id === 'u4');
  assert.notEqual(u2.prompt, u4.prompt);
  assert.notDeepEqual(u2.choices, u4.choices);
  assert.match(u4.choices[u4.answer], /бо захворів/);
});

test('every prerequisite in the expanded graph has at least two diagnostics; exam is unchanged', () => {
  const prerequisites = new Set(content.subjects.flatMap(s => s.topics.flatMap(t => t.requires || [])));
  for (const id of prerequisites) assert.ok(questionsFor('diagnostic', questions).filter(q => q.topic === id).length >= 2, id);
  assert.deepEqual(ids(questionsFor('exam', questions)), ['e1', 'e2', 'h1', 'h2', 'm1', 'm2', 'u1', 'u2']);
  for (const id of ['m4', 'e4', 'u4', 'h4']) assert.ok(!hasPurpose(questions.find(q => q.id === id), 'exam'), id);
});

test('status text matches the number of probes', () => {
  assert.match(hypothesisText({status: 'open', evidence: []}), /не почато/);
  assert.match(hypothesisText({status: 'open', evidence: [{}]}), /1 відповідь із 2/);
  assert.match(hypothesisText({status: 'inconclusive', evidence: [{}, {}]}), /утримується/);
});

test('old and damaged hypotheses are repaired without inventing a two-probe result', () => {
  const attempts = [{id: 'd1', question: 'm1', correct: true, timestamp: 5}];
  const fixed = normalizeHypotheses([
    {id: 'old', topic: 'math.functions', prerequisite: 'math.linear_equations', question: 'm1', status: 'not_supported', diagnosticAttempt: 'd1'},
    {id: 'odd', topic: 'a', prerequisite: 'b', status: 'supported', evidence: [{question: 'x', correct: false}]},
    {id: 'dup', topic: 'a', prerequisite: 'b', status: 'open', evidence: [{question: 'x', correct: true}, {question: 'x', correct: true}]},
    {id: 'two', topic: 'a', prerequisite: 'b', status: 'open', evidence: [{question: 'x', correct: false}, {question: 'y', correct: false}]},
    {topic: 'no-id'}, null, 'junk',
  ], attempts);
  assert.deepEqual(fixed.map(h => [h.id, h.status]), [['old', 'insufficient'], ['odd', 'insufficient'], ['dup', 'open'], ['two', 'supported']]);
  assert.equal(fixed[0].legacy, true);
  assert.deepEqual(fixed[0].evidence.map(e => e.question), ['m1']);
  assert.match(hypothesisText(fixed[0]), /однією відповіддю/);
  assert.equal(fixed[2].evidence.length, 1);
  assert.deepEqual(normalizeHypotheses(null), []);
});

test('index.html has no duplicate element ids', () => {
  const html = readFileSync(new URL('../app/index.html', import.meta.url), 'utf8');
  const counts = {};
  for (const [, id] of html.matchAll(/\sid="([^"]+)"/g)) counts[id] = (counts[id] || 0) + 1;
  assert.deepEqual(Object.entries(counts).filter(([, n]) => n > 1), []);
});

test('removed material uploads do not return to persisted application state', async () => {
  const {defaultState} = await import('../app/app_state.js');
  assert.equal(Object.hasOwn(defaultState(), 'uploads'), false);
  assert.equal(defaultState().onboardingDone, false);
  const app = appSource();
  const store = readFileSync(new URL('../app/state_store.js', import.meta.url), 'utf8');
  assert.match(store, /delete loaded\.uploads/);
  assert.match(store, /delete rest\.uploads/);
  assert.match(app, /createStateStore/);
});

test('first-run guide offers a skippable three-step start without internal method jargon', () => {
  const html = readFileSync(new URL('../app/index.html', import.meta.url), 'utf8');
  const app = appSource();
  assert.match(html, /id="first-run-dialog"/);
  assert.match(html, /id="onboarding-to-placement"/);
  assert.match(html, /id="onboarding-to-subjects"/);
  assert.match(app, /const ONBOARDING_STEPS = \[/);
  assert.doesNotMatch(html, /\bBKT\b|ПЕРЕВІРКА ГІПОТЕЗИ|lesson_check/);
});

test('Ukrainian plural forms for dashboard counters', async () => {
  const {pluralUk} = await import('../app/model.js');
  const f = ['відповідь', 'відповіді', 'відповідей'];
  assert.deepEqual([0, 1, 2, 4, 5, 11, 12, 14, 21, 22, 25, 101, 111].map(n => pluralUk(n, f)),
    ['відповідей', 'відповідь', 'відповіді', 'відповіді', 'відповідей', 'відповідей', 'відповідей', 'відповідей', 'відповідь', 'відповіді', 'відповідей', 'відповідь', 'відповідей']);
});

test('topic labels use correct Ukrainian plural forms and answer review stays in document flow', async () => {
  const {pluralUk} = await import('../app/model.js');
  const forms = ['навчальна тема', 'навчальні теми', 'навчальних тем'];
  assert.deepEqual([1, 2, 5, 11, 21].map(n => pluralUk(n, forms)),
    ['навчальна тема', 'навчальні теми', 'навчальних тем', 'навчальних тем', 'навчальна тема']);
  const app = appSource();
  const css = readFileSync(new URL('../app/styles.css', import.meta.url), 'utf8');
  assert.match(app, /function masteryDeltaMarkup\(/);
  assert.match(app, /function placementDeltaMarkup\(/);
  assert.match(css, /#answer-feedback:not\(\[hidden\]\)\{position:static/);
  assert.match(css, /\.question-actions\{position:static/);
});

test('Leitner uses short unknown retry, one-day hard retry, and 3/7/14/30-day known intervals', async () => {
  const {reviewLeitner, dueCards} = await import('../app/model.js');
  const now = 1_800_000_000_000;
  let state = reviewLeitner({}, 'c1', 'known', now);
  assert.equal(state.c1.box, 2);
  assert.equal(state.c1.dueAt, now + 3 * 86400000);
  assert.equal(dueCards([{id: 'c1'}], state, now).length, 0);
  state = reviewLeitner(state, 'c1', 'unknown', now);
  assert.equal(state.c1.box, 1);
  assert.equal(state.c1.dueAt, now + 10 * 60 * 1000);
  assert.equal(dueCards([{id: 'c1'}], state, now).length, 0);
  assert.equal(dueCards([{id: 'c1'}], state, now + 10 * 60 * 1000).length, 1);
  const hard = reviewLeitner({}, 'c2', 'hard', now);
  assert.equal(hard.c2.dueAt, now + 86400000, 'hard should not be immediately due');
  const known = reviewLeitner({}, 'c3', 'known', now);
  assert.equal(known.c3.dueAt, now + 3 * 86400000);
});

test('card sessions enforce a daily new-card limit, resume pending cards, and count reviews separately', async () => {
  const {selectCardSession} = await import('../app/model.js');
  const now = 1_800_000_000_000;
  const cards = Array.from({length: 8}, (_, i) => ({id: `c${i + 1}`}));
  const state = {c1: {box: 1, dueAt: now - 1}, c2: {box: 2, dueAt: now + 86400000}};
  const session = selectCardSession(cards, state, ['c3'], 3, now);
  assert.deepEqual(session.reviewIds, ['c1']);
  assert.deepEqual(session.newIds, ['c3', 'c4', 'c5']);
  assert.deepEqual(session.cards.map(c => c.id), ['c1', 'c3', 'c4', 'c5']);
  assert.equal(selectCardSession(cards, state, ['c3', 'c4', 'c5'], 3, now).newIds.length, 3);
  assert.deepEqual(selectCardSession(cards, state, [], 0, now).newIds, [], 'zero explicitly disables new cards');
});

test('card session spaces English direction twins by at least four other card families', async () => {
  const {selectCardSession} = await import('../app/model.js');
  const {deterministicSample} = await import('../app/card_games.js');
  const cards = [
    {id: 'word-forward', familyId: 'word'}, {id: 'word-reverse', familyId: 'word'},
    ...Array.from({length: 6}, (_, i) => ({id: `other-${i}`, familyId: `other-${i}`})),
  ];
  const result = selectCardSession(cards, {}, [], 15, 1_800_000_000_000);
  const indexes = result.cards.map(card => card.familyId === 'word' ? result.cards.indexOf(card) : -1).filter(i => i >= 0);
  assert.equal(indexes.length, 2);
  assert.ok(indexes[1] - indexes[0] >= 5);
  assert.deepEqual(new Set(result.newIds), new Set(result.cards.map(card => card.id)));
  for (let seed = 1; seed <= 200; seed++) {
    const shuffled = deterministicSample(cards, seed, cards.length);
    const session = selectCardSession(shuffled, {}, [], 15, 1_800_000_000_000);
    const positions = session.cards.map((card, index) => card.familyId === 'word' ? index : -1).filter(index => index >= 0);
    assert.equal(positions.length, 2, `seed ${seed} keeps both translation cards in the session`);
    assert.ok(positions[1] - positions[0] >= 5, `seed ${seed} separates translation twins`);
  }
});

test('unknown flashcards return after four distinct families without an immediate translation twin', async () => {
  const {advanceCardQueue} = await import('../app/model.js');
  const first = {id: 'forward:word1', familyId: 'word1'};
  const sibling = {id: 'reverse:word1', familyId: 'word1'};
  const others = Array.from({length: 5}, (_, i) => ({id: `c${i}`, familyId: `f${i}`}));
  const advanced = advanceCardQueue([first, sibling, ...others], first, 'unknown');
  assert.deepEqual(advanced.slice(0, 4).map(c => c.id), ['c0', 'c1', 'c2', 'c3']);
  assert.equal(advanced[4].id, first.id);
  assert.equal(advanced.some(c => c.id === sibling.id), false);
  assert.deepEqual(advanceCardQueue([first, sibling, others[0]], first, 'unknown').map(c => c.id), ['c0', first.id]);
  assert.deepEqual(advanceCardQueue([first, ...others], first, 'known').map(c => c.id), others.map(c => c.id));
});

test('NMT response scoring supports single, multiple, matching, ordering, and short numeric answers', async () => {
  const {scoreAnswer} = await import('../app/model.js');
  assert.deepEqual(scoreAnswer({type: 'single_choice', answer: 2}, 2), {score: 1, max: 1, correct: true});
  assert.deepEqual(scoreAnswer({type: 'multiple_choice', select: 3, choices: ['a', 'b', 'c', 'd', 'e', 'f', 'g'], answer: [0, 2, 5]}, [0, 2, 4]), {score: 2, max: 3, correct: false});
  assert.deepEqual(scoreAnswer({type: 'multiple_choice', select: 3, choices: ['a', 'b', 'c', 'd'], answer: [0, 2, 3]}, [0, 1, 2, 3]), {score: 0, max: 3, correct: false});
  assert.deepEqual(scoreAnswer({type: 'matching', answer: {0: 3, 1: 0, 2: 4}}, {0: 3, 1: 1, 2: 4}), {score: 2, max: 3, correct: false});
  assert.deepEqual(scoreAnswer({type: 'ordering', answer: [2, 0, 3, 1], scoring: 'history_endpoints_2026'}, [2, 0, 3, 1]), {score: 3, max: 3, correct: true});
  assert.deepEqual(scoreAnswer({type: 'ordering', answer: [2, 0, 3, 1], scoring: 'history_endpoints_2026'}, [2, 3, 0, 1]), {score: 2, max: 3, correct: false});
  assert.deepEqual(scoreAnswer({type: 'ordering', answer: [2, 0, 3, 1], scoring: 'history_endpoints_2026'}, [0, 2, 3, 1]), {score: 1, max: 3, correct: false});
  assert.deepEqual(scoreAnswer({type: 'ordering', answer: [2, 0, 3, 1], scoring: 'history_endpoints_2026'}, [2, 2, 0, 1]), {score: 0, max: 3, correct: false});
  assert.deepEqual(scoreAnswer({type: 'short_answer', answer: '3.5', max_score: 2}, '3,5'), {score: 2, max: 2, correct: true});
  assert.deepEqual(scoreAnswer({type: 'short_answer', answer: '1650', max_score: 2}, '1 650'), {score: 2, max: 2, correct: true});
  assert.deepEqual(scoreAnswer({type: 'short_answer', answer: '−7,25'}, '-7.25'), {score: 2, max: 2, correct: true});
  assert.deepEqual(scoreAnswer({type: 'short_answer', answer: '3.5'}, '3.6'), {score: 0, max: 2, correct: false});
  assert.deepEqual(scoreAnswer({type: 'cloze_choice', answer: 1}, 1), {score: 1, max: 1, correct: true});
});

test('mistake aggregation separates topics and error types and tolerates legacy attempts', async () => {
  const {aggregateMistakes} = await import('../app/model.js');
  const now = 2_000_000_000_000;
  const rows = [
    {topic: 'math.functions', errorTypeId: 'math.sign', correct: false, timestamp: now - 1000, question: 'm1', chosenText: '−2'},
    {topic: 'math.functions', errorTypeId: 'math.sign', correct: false, timestamp: now - 2 * 86400000, question: 'm2'},
    {topic: 'math.functions', errorTypeId: 'math.formula', correct: false, timestamp: now - 10 * 86400000, question: 'm3'},
    {topic: 'math.functions', correct: true, timestamp: now - 1000, question: 'm4'},
  ];
  const groups = aggregateMistakes(rows, now);
  assert.equal(groups.length, 2);
  assert.deepEqual(groups[0], {topic: 'math.functions', errorType: 'math.sign', total: 2, last7Days: 2,
    recent: [{question: 'm1', timestamp: now - 1000, chosenText: '−2', response: null, chosen: null},
      {question: 'm2', timestamp: now - 2 * 86400000, chosenText: null, response: null, chosen: null}]});
  assert.equal(aggregateMistakes(rows, now, now - 1500).length, 1);
});

test('topic quizzes exclude demo and lesson checks; search finds summaries and questions', async () => {
  const {selectTopicQuiz, searchLearning} = await import('../app/model.js');
  const questions = [
    {id: 'p', topic: 't', purposes: ['practice']},
    {id: 'x', topic: 't', purposes: ['practice', 'exam']},
    {id: 'l', topic: 't', purposes: ['practice', 'lesson_check']},
  ];
  assert.deepEqual(selectTopicQuiz(questions, ['t'], 20).map(q => q.id), ['p']);
  const found = searchLearning({subjects: [{id: 'math', title: 'Математика', topics: [{id: 't', title: 'Рівняння', lesson: {summary: ['Перенеси доданок через знак рівності']}}], questions: [{id: 'q', topic: 't', prompt: 'Знайди корінь рівняння', choices: ['3', '4'], explanation: 'Корінь дорівнює 3'}]}]}, 'корінь');
  assert.ok(found.some(x => x.kind === 'question' && x.question === 'q'));
});

test('search normalizes apostrophes, tolerates one typo, finds cards, and filters by subject', async () => {
  const {searchLearning} = await import('../app/model.js');
  const sample = {subjects: [
    {id: 'ukrainian', title: 'Українська мова', topics: [{id: 'ukr.punctuation', title: 'Апостроф', lesson: {summary: ['Правила апострофа у словах']}}], questions: []},
    {id: 'english', title: 'Англійська', topics: [{id: 'eng.vocabulary', title: 'Vocabulary'}], questions: []},
  ], cards: [{id: 'ukr-card', subject: 'ukrainian', topic: 'ukr.punctuation', front: 'пʼять', back: 'Числівник'}]};
  assert.ok(searchLearning(sample, 'апострофа у словах').some(row => row.kind === 'lesson'));
  assert.ok(searchLearning(sample, 'пять').some(row => row.kind === 'card'));
  assert.equal(searchLearning(sample, 'апострофа', 'english').length, 0);
  assert.ok(searchLearning(sample, 'апострофо').some(row => row.kind === 'lesson'), 'one typo in a long word is tolerated');
  const historyResults = searchLearning(content, 'Розташуй події', 'history');
  assert.ok(historyResults.some(row => row.question === 'h32'));
  assert.ok(historyResults.every(row => row.subject === 'history'));
  assert.ok(searchLearning(content, '49 5', 'math').some(row => row.question === 'm31'));
  assert.ok(searchLearning(content, 'Розв’яжіть рівняння: 3x − 5 = 10', 'math').some(row => row.question === 'm1'));
});

test('backup validation rejects malformed data and accepts current local state', async () => {
  const {makeBackup, validateBackup, parseBackupText} = await import('../app/model.js');
  const state = {attempts: [], bookmarks: [], mastery: {}};
  assert.equal(validateBackup(makeBackup(state)).ok, true);
  assert.equal(makeBackup(state).version, 2);
  assert.equal(validateBackup({format: 'vektor-progress', version: 1, state}).ok, true, 'legacy backup version 1 remains importable');
  assert.equal(validateBackup({format: 'other', state}).ok, false);
  assert.equal(validateBackup(makeBackup({...state, planner: {minutesPerDay: -50, examDate: '', focusTopics: []}})).ok, false, 'damaged planner minutes are rejected');
  assert.equal(validateBackup(makeBackup({...state, planner: {minutesPerDay: 20, examDate: '2026-02-30', focusTopics: []}})).ok, false, 'impossible planner dates are rejected');
  assert.equal(validateBackup(makeBackup({...state, planner: {minutesPerDay: 20, examDate: '2026-11-20', focusTopics: ['math.algebra']}})).ok, true, 'valid planner settings remain importable');
  assert.equal(validateBackup(makeBackup({...state, attempts: [{topic: 5}]})).ok, false, 'junk attempt rows are rejected');
  assert.equal(validateBackup(makeBackup({...state, attempts: [{id: 'a1', topic: 't', question: 'q', correct: true, timestamp: 1700000000000}]})).ok, true, 'a real attempt is accepted');
  assert.equal(parseBackupText('{bad').reason, 'Файл пошкоджений або не є резервною копією AXON. Прогрес не змінено.');
  assert.equal(parseBackupText(JSON.stringify(makeBackup(state))).ok, true);
});

test('participant IDs are UUIDs; changing code preserves historical attempt pseudonyms', async () => {
  const {makeParticipantId, attemptsToCsv, ATTEMPT_CSV_COLUMNS, withFutureParticipantCode} = await import('../app/model.js');
  const cryptoStub = {getRandomValues(bytes) { bytes.fill(1); return bytes; }};
  assert.match(makeParticipantId(cryptoStub), /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/);
  const csv = attemptsToCsv([
    {timestamp: 2000, subject: 'math', topic: 'a', question: 'q2', response: 'A, "B"\nC', correct: false, score: 0, max: 1, mode: 'learn', contentVersion: 'v1', errorTypeId: 'e', name: 'must-not-export'},
    {timestamp: 1000, subject: 'math', topic: 'a', question: 'q1', response: 1, correct: true, score: 1, max: 1, mode: 'learn', contentVersion: 'v1'},
  ], 'participant-1234');
  assert.ok(csv.startsWith(`${ATTEMPT_CSV_COLUMNS.join(',')}\r\nparticipant-1234,math,a,q1,[],1,1,1,1,`));
  assert.ok(ATTEMPT_CSV_COLUMNS.includes('skill_ids'));
  assert.ok(csv.includes('"A, ""B""\nC"'));
  assert.doesNotMatch(ATTEMPT_CSV_COLUMNS.join(','), /name|email|phone/i);
  assert.doesNotMatch(csv, /must-not-export/);
  assert.equal(attemptsToCsv([]), `${ATTEMPT_CSV_COLUMNS.join(',')}\r\n`);
  const before = {participantId: 'old-code', attempts: [{participantId: 'old-code', id: 'a1'}]};
  const after = withFutureParticipantCode(before, 'new-code');
  assert.equal(after.participantId, 'new-code');
  assert.equal(after.attempts[0].participantId, 'old-code');
});

test('distractor misconception tags are optional observations and export to CSV', async () => {
  const {misconceptionForResponse, attemptsToCsv} = await import('../app/model.js');
  const choice = {type: 'single_choice', choice_misconceptions: [null, 'misconception.math.sign_on_transpose', null]};
  assert.equal(misconceptionForResponse(choice, 1), 'misconception.math.sign_on_transpose');
  assert.equal(misconceptionForResponse(choice, 2), '');
  const numeric = {type: 'short_answer', known_wrong_values: [{value: '−3', misconception_id: 'misconception.math.partial_division'}]};
  assert.equal(misconceptionForResponse(numeric, '3'), '');
  assert.equal(misconceptionForResponse(numeric, '−3'), 'misconception.math.partial_division');
  assert.equal(misconceptionForResponse(numeric, '-3'), 'misconception.math.partial_division');
  assert.equal(misconceptionForResponse(numeric, '2'), '');
  const csv = attemptsToCsv([{participantId: 'P01', subject: 'math', topic: 'math.x', question: 'q1', correct: false, misconceptionId: 'misconception.math.sign_on_transpose'}]);
  assert.match(csv.split('\r\n')[0], /misconception_id$/);
  assert.match(csv, /misconception\.math\.sign_on_transpose/);
});

test('IndexedDB adapter reports unsupported storage without throwing synchronously', async () => {
  const {openAttemptStore, initializeAttemptHistory} = await import('../app/attempt_store.js');
  await assert.rejects(openAttemptStore(undefined), /IndexedDB недоступна/);
  const attempts = Array.from({length: 250}, (_, i) => ({id: `a${i}`, timestamp: 250 - i}));
  const fallback = await initializeAttemptHistory({factory: undefined, localAttempts: attempts, participantId: 'qa-code'});
  assert.equal(fallback.mode, 'limited');
  assert.equal(fallback.store, null);
  assert.equal(fallback.attempts.length, 200);
  assert.equal(fallback.attempts[0].participantId, 'qa-code');
  assert.match(fallback.warning, /IndexedDB недоступна/);
});

test('attempts created while slow IndexedDB opens are drained into the complete journal', async () => {
  const {initializeAttemptHistory} = await import('../app/attempt_store.js');
  const rows = [];
  let pending = [];
  let injectedDuringRead = false;
  const store = {
    async putMany(batch) { rows.push(...batch); },
    async getAll() {
      if (!injectedDuringRead) {
        injectedDuringRead = true;
        pending.push({id: 'during-read', timestamp: 3, participantId: 'P01'});
      }
      return [...rows];
    },
    close() {},
  };
  const initializing = initializeAttemptHistory({
    localAttempts: [{id: 'before', timestamp: 1}], participantId: 'P01',
    pendingAttempts: () => pending.splice(0),
    openStore: async () => { await new Promise(resolve => setTimeout(resolve, 15)); return store; },
  });
  await new Promise(resolve => setTimeout(resolve, 2));
  pending.push({id: 'during', timestamp: 2, participantId: 'P01'});
  const result = await initializing;
  assert.equal(result.mode, 'indexeddb');
  assert.deepEqual(result.attempts.map(row => row.id), ['during-read', 'during', 'before']);
});

test('pilot codes are validated, assigned reproducibly and balanced over P01–P99', async () => {
  const {pilotVariant, validPilotCode, shouldRecordRecommendation, isPilotSubjectInScope, restrictContentToMathPilot, makePilotExport} = await import('../app/pilot.js');
  assert.equal(validPilotCode('P07'), true);
  assert.equal(validPilotCode('name'), false);
  assert.equal(validPilotCode('P100'), false);
  assert.equal(isPilotSubjectInScope('math'), true);
  assert.equal(isPilotSubjectInScope('english'), false);
  const officialQuestion = {id: 'official', source: 'official-nmt', topic: 'math.core'};
  const scoped = restrictContentToMathPilot({subjects: [
    {id: 'math', topics: [{id: 'math.core'}, {id: 'math.future', pilot_scope: false}], questions: [{id: 'seed', source: 'owner-notes', topic: 'math.core'}, {id: 'check', purposes: ['lesson_check'], topic: 'math.core'}, {id: 'template', source: 'author-template', topic: 'math.core'}, {id: 'future', source: 'author-template', topic: 'math.future'}, officialQuestion]},
    {id: 'english', questions: [{id: 'e1'}]},
  ], math_skills: [{id: 'core-skill', topic: 'math.core'}, {id: 'future-skill', topic: 'math.future'}], cards: [{id: 'm', subject: 'math', topic: 'math.core'}, {id: 'future-card', subject: 'math', topic: 'math.future'}, {id: 'e', subject: 'english'}], task_guides: {'math:single_choice': {}, 'english:single_choice': {}}}, [
    {source: {id: 'official-nmt', org: 'УЦОЯО'}, questions: [officialQuestion]},
  ]);
  assert.deepEqual(scoped.subjects.map(subject => subject.id), ['math']);
  assert.deepEqual(scoped.subjects[0].topics.map(topic => topic.id), ['math.core']);
  assert.deepEqual(scoped.subjects[0].questions.map(question => question.id), ['check', 'template', 'official']);
  assert.equal(scoped.subjects[0].questions[2].key_source, 'УЦОЯО');
  assert.equal(scoped.subjects[0].questions[2].explanation_review_status, 'not_reviewed_by_teacher');
  assert.deepEqual(scoped.math_skills.map(skill => skill.id), ['core-skill']);
  assert.deepEqual(scoped.cards.map(card => card.id), ['m']);
  assert.deepEqual(Object.keys(scoped.task_guides), ['math:single_choice']);
  assert.equal(pilotVariant('P07'), pilotVariant('p07'));
  const counts = ['frequency', 'bkt_graph'].map(variant => Array.from({length: 99}, (_, i) => pilotVariant(`P${String(i + 1).padStart(2, '0')}`)).filter(x => x === variant).length);
  assert.ok(counts.every(n => n >= 40 && n <= 59), `assignment ratio should stay 40–60%: ${counts}`);
  assert.equal(shouldRecordRecommendation([{action: 'shown', shownTopicIds: ['a', 'b'], timestamp: 1000}], ['b', 'a'], 2000), false);
  assert.equal(shouldRecordRecommendation([{action: 'shown', shownTopicIds: ['a'], timestamp: 1000}], ['a'], 601001), true);
  const bundle = makePilotExport({participantId: 'P07', exportedAt: '2026-11-07T10:00:00.000Z', contentVersion: 'c1', bktVersion: 'b1', variant: 'frequency', consentAt: 'consent', pilotStartedAt: 'start', appVersion: 'v0.1.0', attempts: [{id: 'a1', participantId: 'P07', subject: 'math', topic: 'math.t', question: 'q', correct: false, timestamp: 1550, skills: ['math.skill.linear_transposition'], misconceptionId: 'misconception.math.sign_on_transpose', name: 'must not export'}, {id: 'a2', participantId: 'P07', subject: 'english', topic: 'eng.t', question: 'q2', correct: false, timestamp: 1600}], recommendationEvents: [{id: 'r1', participantId: 'P07', timestamp: 2, variant: 'frequency', contentVersion: 'c1', action: 'shown', shownTopicIds: ['math.t'], name: 'must not export'}, {id: 'r2', participantId: 'P07', timestamp: 3, variant: 'frequency', contentVersion: 'c1', action: 'shown', shownTopicIds: ['eng.t']}]});
  assert.equal(bundle.consentAt, 'consent'); assert.equal(bundle.pilotStartedAt, 'start'); assert.equal(bundle.appVersion, 'v0.1.0');
  assert.equal(bundle.attempts[0].timestamp_utc, '1970-01-01T00:00:02.000Z');
  assert.equal(bundle.format, 'vektor-pilot');
  assert.deepEqual(Object.keys(bundle).sort(), ['attempts', 'appVersion', 'bktVersion', 'consentAt', 'contentVersion', 'exportedAt', 'format', 'participantId', 'pilotStartedAt', 'recommendationEvents', 'variant', 'version'].sort());
  assert.deepEqual(Object.keys(bundle.attempts[0]).sort(), ['id', 'participant_id', 'subject_id', 'topic_id', 'question_id', 'skill_ids', 'response', 'correct', 'score', 'max_score', 'seconds', 'timestamp_utc', 'mode', 'content_version', 'error_type_id', 'misconception_id'].sort());
  assert.deepEqual(Object.keys(bundle.recommendationEvents[0]).sort(), ['id', 'participantId', 'timestamp', 'variant', 'contentVersion', 'action', 'shownTopicIds'].sort());
  assert.equal(bundle.attempts[0].correct, 0);
  assert.equal(bundle.attempts.length, 1, 'non-math pilot attempts must not enter the research export');
  assert.equal(bundle.recommendationEvents.length, 1, 'non-math recommendations must not enter the research export');
  assert.equal(bundle.attempts[0].participant_id, 'P07');
  assert.equal(bundle.attempts[0].misconception_id, 'misconception.math.sign_on_transpose');
  assert.deepEqual(bundle.attempts[0].skill_ids, ['math.skill.linear_transposition']);
});

test('IndexedDB v1 upgrade creates recommendation log without replacing attempt history', async () => {
  const {openAttemptStore, DB_VERSION, ATTEMPT_STORE, RECOMMENDATION_STORE} = await import('../app/attempt_store.js');
  assert.equal(DB_VERSION, 2);
  const maps = new Map([[ATTEMPT_STORE, new Map([['old', {id: 'old', participantId: 'P01'}]])]]);
  const db = {
    objectStoreNames: {contains: name => maps.has(name)},
    createObjectStore(name) { maps.set(name, new Map()); return {createIndex() {}}; },
    transaction(name) {
      const tx = {objectStore() {
        const rows = maps.get(name);
        return {
          getAll() { const request = {result: [...rows.values()]}; setTimeout(() => tx.oncomplete?.(), 0); return request; },
          put(row) { rows.set(row.id, row); setTimeout(() => tx.oncomplete?.(), 0); return {result: row.id}; },
          clear() { rows.clear(); setTimeout(() => tx.oncomplete?.(), 0); return {}; },
        };
      }};
      return tx;
    }, close() {},
  };
  const factory = {open(_name, version) {
    const request = {result: db};
    setTimeout(() => { if (version > 1) request.onupgradeneeded?.(); request.onsuccess?.(); }, 0);
    return request;
  }};
  const store = await openAttemptStore(factory);
  assert.ok(maps.has(RECOMMENDATION_STORE));
  assert.deepEqual(await store.getAll(), [{id: 'old', participantId: 'P01'}]);
  await store.putRecommendationEvent({id: 'r1', action: 'shown'});
  assert.deepEqual(await store.getRecommendationEvents(), [{id: 'r1', action: 'shown'}]);
});

test('weekly plan distributes card reviews inside the selected minute budget', async () => {
  const {weeklyPlan, LEARNING_MINUTES} = await import('../app/model.js');
  const topics = Array.from({length: 7}, (_, i) => ({id: `t${i}`}));
  const plan = weeklyPlan(topics, {}, [], 20, 171);
  assert.equal(LEARNING_MINUTES.card, 0.3);
  assert.equal(LEARNING_MINUTES.question, 1.5);
  assert.equal(LEARNING_MINUTES.lesson, 8);
  assert.equal(plan.reduce((n, d) => n + d.reviewCards, 0), 171);
  assert.ok(plan.every(d => d.estimatedMinutes <= d.minutes));
  assert.deepEqual(plan.map(d => d.reviewCards), [25, 25, 25, 24, 24, 24, 24]);
  assert.equal(plan[0].estimatedMinutes, 20);
  assert.equal(plan[0].questionCount, 3);
  assert.ok(weeklyPlan(topics, {}, [], 5, 10).every(d => d.estimatedMinutes <= 5));
});

test('weekly plan alternates subjects while prioritizing weaker topics and uses the daily minute budget', async () => {
  const {weeklyPlan} = await import('../app/model.js');
  const topics = ['math', 'english', 'ukrainian', 'history'].flatMap(subjectId =>
    Array.from({length: 3}, (_, i) => ({id: `${subjectId}-${i}`, subjectId})));
  const plan = weeklyPlan(topics, {}, [], 20, 0);
  const subjectByTopic = Object.fromEntries(topics.map(topic => [topic.id, topic.subjectId]));
  const subjects = plan.map(day => subjectByTopic[day.topics[0]]);
  assert.ok(subjects.every((subject, index) => index === 0 || subject !== subjects[index - 1]));
  assert.ok(plan.every(day => day.estimatedMinutes <= day.minutes && day.estimatedMinutes >= 19));
});

test('accessibility hooks found in browser QA stay in the markup and code', () => {
  const html = readFileSync(new URL('../app/index.html', import.meta.url), 'utf8');
  const app = appSource();
  const css = readFileSync(new URL('../app/styles.css', import.meta.url), 'utf8');
  // every switch has a visible label it points to
  for (const [, tag] of html.matchAll(/(<button[^>]*role="switch"[^>]*>)/g)) {
    const ref = /aria-labelledby="([^"]+)"/.exec(tag)?.[1];
    assert.ok(ref && html.includes(`id="${ref}"`), `switch without name: ${tag}`);
  }
  assert.match(html, /id="mini-chart"[^>]*role="img"/);
  assert.match(html, /id="answer-feedback"[^>]*aria-live="polite"/, 'practice feedback must be announced');
  assert.match(app, /\$\('#sidebar'\)\.inert = /, 'closed mobile menu must be inert');
  assert.match(app, /'#daily-goal'\)\.addEventListener\('change'[^\n]*updateDashboard\(\)/, 'goal change must redraw the dashboard');
  assert.match(css, /body\[data-theme="light"\] \.answer-feedback\.wrong\{[^}]*color:#/, 'readable feedback colour in light theme');
});
