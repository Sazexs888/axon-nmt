import test from 'node:test';
import assert from 'node:assert/strict';
import {createStateStore} from '../app/state_store.js';
import {defaultState, STORE_KEY, LEGACY_STORE_KEY} from '../app/app_state.js';

function memoryStorage(initial = {}) {
  const data = new Map(Object.entries(initial));
  return {
    getItem: key => data.get(key) ?? null,
    setItem: (key, value) => data.set(key, String(value)),
    removeItem: key => data.delete(key),
    data,
  };
}

test('v1 migration keeps attempts and preferences, removes invented mastery and obsolete uploads', () => {
  const storage = memoryStorage({[LEGACY_STORE_KEY]: JSON.stringify({
    participantId: 'legacy-user', attempts: [{timestamp: 123, questionId: 'q1', correct: true}],
    mastery: {invented: 0.99}, uploads: [{name: 'private'}], minutes: 50,
    planner: {minutesPerDay: 30, examDate: '2026-12-01'}, theme: 'light',
  })});
  const state = createStateStore({storage, topicById: id => id === 'math.numbers'}).loadState();
  assert.equal(state.migratedFromV1, true);
  assert.deepEqual(state.mastery, {});
  assert.equal(state.attempts[0].id, 'legacy-123-0');
  assert.equal(state.totalSeconds, 3000);
  assert.equal(state.minutes, 50);
  assert.equal(state.theme, 'white');
  assert.equal(state.uploads, undefined);
});

test('saved state repair bounds user data, rejects invalid pilot codes and filters unknown planner topics', () => {
  const store = createStateStore({storage: memoryStorage(), topicById: id => id === 'math.numbers'});
  const state = store.repairState({...defaultState(), pilot: {enabled: true, code: 'bad'}, cardNewLimit: 999,
    questionNotes: {ok: 'x'.repeat(4500), invalid: 4}, planner: {examDate: '2026-02-30', minutesPerDay: 999, focusTopics: ['math.numbers', 'unknown']},
    bookmarks: ['q1', 'q1', 4], cardSchedule: {broken: null, good: {box: 9, dueAt: -1, reviews: -2, lastRating: 'wrong'}}});
  assert.equal(state.pilot.enabled, false);
  assert.equal(state.pilot.declined, true);
  assert.equal(state.cardNewLimit, 100);
  assert.equal(state.questionNotes.ok.length, 4000);
  assert.deepEqual(state.planner.focusTopics, ['math.numbers']);
  assert.equal(state.planner.examDate, '');
  assert.equal(state.planner.minutesPerDay, 180);
  assert.deepEqual(state.bookmarks, ['q1']);
  assert.equal(state.cardSchedule.broken, undefined);
  assert.deepEqual(state.cardSchedule.good, {box: 5, dueAt: 0, reviews: 0, lastRating: undefined});
});

test('saved onboarding preferences keep only valid subject ids and an aspirational 100–200 score', () => {
  const store = createStateStore({storage: memoryStorage(), topicById: () => false});
  const state = store.repairState({...defaultState(), selectedSubjects: ['math', 'bad', 'math'], planner: {targetScore: 175}});
  assert.deepEqual(state.selectedSubjects, ['math']);
  assert.equal(state.planner.targetScore, 175);
  const invalid = store.repairState({...defaultState(), planner: {targetScore: 245}});
  assert.equal(invalid.planner.targetScore, null);
});

test('profile preferences migrate safely and keep personal theme, typography, sound and subject goals bounded', () => {
  const store = createStateStore({storage: memoryStorage()});
  const state = store.repairState({...defaultState(),theme:'unknown',themeMode:'bad',accent:'neon',profile:{name:'  Оля  ',avatarColor:'rainbow',typography:{uiFamily:'bad',uiScale:999,uiWeight:900,readingFamily:'bad',readingScale:40,lineHeight:9,letterSpacing:.5,columnWidth:1200}},planner:{targetScores:{math:175,english:230,history:'x'}},soundscape:{kind:'rain',volume:3,sleepMinutes:45,enabled:true}});
  assert.equal(state.theme,'graphite');
  assert.equal(state.themeMode,'manual');
  assert.equal(state.accent,'violet');
  assert.equal(state.profile.name,'Оля');
  assert.equal(state.profile.avatarColor,'violet');
  assert.equal(state.profile.visualMotion,'calm');
  assert.deepEqual(state.profile.typography,{uiFamily:'system',uiScale:140,uiWeight:500,readingFamily:'system',readingScale:90,lineHeight:2.2,letterSpacing:.08,columnWidth:920});
  assert.deepEqual(state.planner.targetScores,{math:175,ukrainian:null,history:null,english:null});
  assert.deepEqual(state.soundscape,{kind:'rain',volume:.6,sleepMinutes:0,enabled:false});
});

test('optional ambient motion is off by default and invalid values normalize to calm', () => {
  const store = createStateStore({storage: memoryStorage()});
  assert.equal(defaultState().profile.visualMotion, 'calm');
  assert.equal(store.repairState({...defaultState(), profile:{...defaultState().profile, visualMotion:'aurora'}}).profile.visualMotion, 'aurora');
  assert.equal(store.repairState({...defaultState(), profile:{...defaultState().profile, visualMotion:'particles'}}).profile.visualMotion, 'calm');
});

test('course progress is bounded and safely migrated with local state', () => {
  const store = createStateStore({storage: memoryStorage()});
  const state = store.repairState({...defaultState(), courseProgress: {
    'math.lesson.01': {scrollTop: 9999999, bookmarked: 1, completedAt: -1, reviewDueAt: -20, reviewStage: 7, quizCorrect: 12, note: 'n'.repeat(5000), highlight: 'selected words'},
    invalid: null,
  }});
  assert.deepEqual(state.courseProgress['math.lesson.01'], {
    scrollTop: 1000000, bookmarked: true, completedAt: 0, reviewDueAt: 0, reviewStage: 3, quizCorrect: 10,
    note: 'n'.repeat(4000), highlight: 'selected words', courseCards: [],
  });
  assert.equal(state.courseProgress.invalid, undefined);
  const entry = store.repairState({...defaultState(), courseProgress: {'course-entry.math': {quizCorrect: 10, quizTotal: 10, completedAt: 1}}}).courseProgress['course-entry.math'];
  assert.equal(entry.quizCorrect, 10, 'a perfect entry check survives a reload');
  assert.equal(entry.quizTotal, 10);
});

test('corrupt JSON is copied aside, then saving continues; save failures do not throw', () => {
  const storage = memoryStorage({[STORE_KEY]: '{broken'});
  const store = createStateStore({storage});
  const state = store.loadState();
  assert.equal(store.isCorrupt(), true, 'the learner is told about the damage');
  assert.equal(storage.getItem(store.damagedKey), '{broken', 'raw text is preserved');
  assert.equal(store.saveState(state), true, 'settings and onboarding keep saving');
  const blocked = createStateStore({storage: {getItem: key => key === STORE_KEY ? '{broken' : null, setItem: () => { throw new Error('quota'); }}});
  blocked.loadState();
  assert.equal(blocked.isBlocked(), true, 'without a safe copy nothing is overwritten');
  const notObject = createStateStore({storage: memoryStorage({[STORE_KEY]: '"str"'})});
  assert.equal(notObject.loadState()['0'], undefined, 'a non-object value is not spread into the state');
  const throwing = createStateStore({storage: {getItem: () => null, setItem: () => { throw new Error('quota'); }}});
  assert.equal(throwing.saveState(defaultState()), false);
});

test('save writes a bounded local snapshot and notifies other tabs', () => {
  const storage = memoryStorage();
  const notifications = [];
  const store = createStateStore({storage, notify: event => notifications.push(event)});
  const state = {...defaultState(), attempts: Array.from({length: 205}, (_, i) => ({id: `a${i}`}))};
  assert.equal(store.saveState(state), true);
  const saved = JSON.parse(storage.getItem(STORE_KEY));
  assert.equal(saved.attempts.length, 200);
  assert.deepEqual(notifications, [{type: 'state'}]);
});
