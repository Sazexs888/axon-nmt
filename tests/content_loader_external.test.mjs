// External (Gemini) packs: races, mock exams, skills and short-answer keys.
import test from 'node:test';
import assert from 'node:assert/strict';
import {loadApplicationContent} from '../app/content_loader.js';
import {scoreAnswer} from '../app/model.js';

const json = data => ({ok: true, json: async () => structuredClone(data)});
const draft = (id, subject, extra = {}) => ({id, subject, status: 'draft', reviewed_at: null, type: 'single_choice', choices: ['a', 'b'], answer: 1, ...extra});

function installFetch(files) {
  const calls = [];
  const original = {fetch: globalThis.fetch, document: globalThis.document};
  globalThis.document = {baseURI: 'http://localhost/app/'};
  globalThis.fetch = async url => {
    const key = new URL(String(url), globalThis.document.baseURI).pathname;
    calls.push(key);
    await new Promise(resolve => setTimeout(resolve, 1)); // make overlapping calls really overlap
    if (key in files) return json(files[key]);
    return {ok: false, status: 404, json: async () => ({})};
  };
  return {calls, restore() { globalThis.fetch = original.fetch; globalThis.document = original.document; }};
}

const seed = {content_version: 't', sources: [], cards: [], models: {}, subjects: ['math', 'english', 'ukrainian', 'history'].map(id => ({id, topics: [], questions: []}))};

test('pack loading is race-free, registers math skills and fills missing short-answer keys', async () => {
  const env = installFetch({
    '/data/seed_content.json': seed,
    '/data/official/math/index.json': {format: 'vektor-official-math-index', banks: []},
    '/data/generated/gemini/manifest.json': {format: 'vektor-gemini-pack2-manifest', version: 1,
      subjects: {math: 'math.json', history: {index: 'history_index.json'}},
      mocks: {math: 'mock/math.json', english: 'mock/english.json'}, references: ['reference/math.json']},
    '/data/generated/gemini/math.json': {format: 'vektor-gemini-subject', questions: [
      draft('M.1', 'math', {skills: ['math.skill.percent']}),
      draft('M.2', 'math', {type: 'short_answer', choices: undefined, answer: undefined, accepted_answers: ['1,5', '1.5'], skills: ['math.skill.percent']}),
      draft('M.hidden', 'math', {hidden: true}),
    ]},
    '/data/generated/gemini/history_index.json': {format: 'vektor-gemini-subject-index', chunks: {'hist.a': {file: 'history/a.json'}}},
    '/data/generated/gemini/history/a.json': {format: 'vektor-gemini-subject-chunk', questions: [draft('H.1', 'history')]},
    '/data/generated/gemini/mock/math.json': {format: 'vektor-gemini-mocks', variants: [{subject: 'math', variant: 1}, {subject: 'math', variant: 2}]},
    '/data/generated/gemini/mock/english.json': {format: 'vektor-gemini-mocks', variants: [{subject: 'english', variant: 1}]},
    '/data/generated/gemini/reference/math.json': {id: 'math-ref', sections: []},
  });
  try {
    const content = await loadApplicationContent();
    const math = content.subjects.find(s => s.id === 'math');
    // Concurrent navigation used to load the same bank twice and crash on duplicate ids.
    await Promise.all([content.ensureGeminiPack2Subject('math'), content.ensureGeminiPack2Subject('math'),
      content.ensureGeminiPack2Topic('history', 'hist.a'), content.ensureGeminiPack2Topic('history', 'hist.a')]);
    assert.equal(env.calls.filter(path => path.endsWith('/gemini/math.json')).length, 1);
    assert.equal(env.calls.filter(path => path.endsWith('/history/a.json')).length, 1);
    assert.deepEqual(math.questions.map(q => q.id), ['M.1', 'M.2']);
    assert.deepEqual(content.math_question_skills['M.1'], ['math.skill.percent']);
    const short = math.questions.find(q => q.id === 'M.2');
    assert.equal(short.answer, '1,5');
    assert.equal(scoreAnswer(short, '1.5').correct, true);
    assert.equal(await content.ensureGeminiPack2Subject('math'), false);
    // Opening the English mocks must not drop the math ones; reopening must not duplicate.
    await content.ensureGeminiPack2Mocks('math');
    await content.ensureGeminiPack2Mocks('english');
    await content.ensureGeminiPack2Mocks('math');
    assert.deepEqual(content.geminiPack2.mockExams.map(m => `${m.subject}:${m.variant}`), ['math:1', 'math:2', 'english:1']);
    const reference = await Promise.all([content.ensureGeminiPack2Reference('math'), content.ensureGeminiPack2Reference('math')]);
    assert.equal(reference[0].id, 'math-ref');
    assert.equal(reference[1], reference[0]);
    assert.equal(env.calls.filter(path => path.endsWith('/reference/math.json')).length, 1);
  } finally {
    env.restore();
  }
});

test('a missing external manifest is optional, a malformed external question is rejected', async () => {
  const env = installFetch({
    '/data/seed_content.json': seed,
    '/data/official/math/index.json': {format: 'vektor-official-math-index', banks: []},
    '/data/generated/vektor1/manifest.json': {format: 'vektor-gemini-vektor1-manifest', version: 1, subjects: {history: 'history.json'}, mocks: {history: 'mock.json'}},
    '/data/generated/vektor1/history.json': {questions: [{...draft('V.1', 'history'), status: 'reviewed'}]},
    '/data/generated/vektor1/mock.json': {variants: [{subject: 'history', variant: 1}]},
  });
  const warn = console.warn;
  console.warn = () => {};
  try {
    const content = await loadApplicationContent();
    assert.equal(await content.ensureGeminiPack2Subject('math'), false);
    await assert.rejects(content.ensureVektor1Subject('history'), /Некоректне завдання/);
    await content.ensureVektor1Mocks('history');
    await content.ensureVektor1Mocks('history');
    assert.equal(content.geminiVektor1.mockExams.length, 1);
  } finally {
    console.warn = warn;
    env.restore();
  }
});
