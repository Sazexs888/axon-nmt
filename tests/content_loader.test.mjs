import test from 'node:test';
import assert from 'node:assert/strict';
import {loadApplicationContent} from '../app/content_loader.js';

const jsonResponse = data => ({ok: true, json: async () => data});

test('official subject banks load on demand and concurrent requests are deduplicated', async () => {
  globalThis.document = {baseURI: 'http://localhost/app/'};
  const calls = [];
  const banks = {
    'http://localhost/data/official/math/nmt-2023-demo.json': {format: 'vektor-official-math', version: 1, questions: [{id: 'm-lazy'}]},
    'http://localhost/data/official/english/index.json': {format: 'vektor-official-english-index', banks: [{file: 'bank.json'}]},
    'http://localhost/data/official/english/bank.json': {format: 'vektor-official-english', version: 1, questions: [{id: 'e-lazy'}]},
    'http://localhost/data/official/ukrainian/index.json': {format: 'vektor-official-language-index', banks: [{file: 'bank.json'}]},
    'http://localhost/data/official/ukrainian/bank.json': {format: 'vektor-official-ukrainian', version: 1, questions: [{id: 'u-lazy'}]},
    'http://localhost/data/official/history/index.json': {format: 'vektor-official-history-index', banks: [{file: 'bank.json'}]},
    'http://localhost/data/official/history/bank.json': {format: 'vektor-official-history', version: 1, questions: [{id: 'h-lazy'}]},
  };
  const originals = {fetch: globalThis.fetch, document: globalThis.document};
  const seed = {content_version: 'test', sources: [{id: 'owner-hmt-notes-2026'}], cards: [], subjects: ['math', 'english', 'ukrainian', 'history'].map(id => ({id, topics: [], questions: []}))};
  globalThis.fetch = async url => {
    const key = new URL(String(url), globalThis.document.baseURI).href;
    calls.push(key);
    if (key.endsWith('/seed_content.json')) return jsonResponse(seed);
    if (key.endsWith('/vocab_1000.json')) return jsonResponse({format: 'vektor-english-vocabulary', version: 1, target_count: 1000, words: [{id: 'eng-vocab-test', word: 'travel', pos: 'noun', ua: ['подорож'], example_en: 'Travel can be exciting.', example_ua: 'Подорожі можуть бути захопливими.', topic: 'travel', level: 'A2', freq_rank: 200, source: 'owner-hmt-notes-2026', status: 'draft'}]});
    if (key.endsWith('/gemini_bank2.json')) return jsonResponse({format: 'vektor-gemini-bank2', version: 1, source: {id: 'gemini2-test'}, questions: [{id: 'gem2-history', subject: 'history', type: 'ordering', items: ['a','b','c'], answer: [0,1,2], status: 'draft', reviewed_at: null}]});
    if (key.endsWith('/gemini_bank.json')) return jsonResponse({format: 'vektor-gemini-bank', version: 1, source: {id: 'gemini-test'}, questions: [{id: 'gem-math', subject: 'math', choices: ['a'], answer: 0, status: 'draft', reviewed_at: null}, {id: 'gem-english', subject: 'english', choices: ['a'], answer: 0, status: 'draft', reviewed_at: null}, {id: 'gem-ukrainian', subject: 'ukrainian', choices: ['a'], answer: 0, status: 'draft', reviewed_at: null}, {id: 'gem-history', subject: 'history', choices: ['a'], answer: 0, status: 'draft', reviewed_at: null}]});
    if (key.endsWith('/math_items.json')) return jsonResponse({format: 'vektor-generated-math', questions: [{id: 'm-generated'}], misconceptions: [{id: 'misconception-test'}]});
    if (key.endsWith('/official/math/index.json')) return jsonResponse({format: 'vektor-official-math-index', banks: [{file: 'nmt-2023-demo.json', year: 2023}]});
    if (banks[key]) return jsonResponse(banks[key]);
    throw new Error(`Unexpected test fetch: ${key}`);
  };
  try {
    const content = await loadApplicationContent();
    assert.equal(content.isGeneratedMathLoaded(), false);
    assert.equal(calls.some(url => url.endsWith('/math_items.json')), false);
    assert.equal(content.englishVocabulary.loaded, false);
    assert.equal(content.cards.length, 0);
    assert.equal(calls.some(url => url.endsWith('/vocab_1000.json')), false);
    const vocabLoads = await Promise.all([content.ensureEnglishVocabularyLoaded(), content.ensureEnglishVocabularyLoaded()]);
    assert.deepEqual(vocabLoads, [true, true]);
    assert.equal(content.englishVocabulary.count, 1);
    assert.equal(content.englishVocabulary.loaded, true);
    assert.equal(content.cards[0].front, 'travel');
    assert.equal(content.cards[0].deckId, 'eng.vocabulary:travel');
    assert.equal(calls.filter(url => url.endsWith('/vocab_1000.json')).length, 1);
    assert.equal(content.isSubjectLoaded('math'), true);
    assert.equal(content.isSubjectLoaded('english'), false);
    assert.equal(calls.some(url => url.includes('/official/english/')), false);
    assert.equal(calls.some(url => url.endsWith('/official/math/nmt-2023-demo.json')), false);
    const generatedLoads = await Promise.all([content.ensureGeneratedMathLoaded(), content.ensureGeneratedMathLoaded()]);
    assert.deepEqual(generatedLoads, [true, true]);
    assert.equal(content.isGeneratedMathLoaded(), true);
    assert.deepEqual(content.subjects.find(subject => subject.id === 'math').questions.map(question => question.id), ['m-generated']);
    assert.equal(content.math_misconceptions[0].id, 'misconception-test');
    assert.equal(calls.filter(url => url.endsWith('/math_items.json')).length, 1);
    assert.equal(await content.ensureOfficialMathLoaded(2023), true);
    assert.deepEqual(content.subjects.find(subject => subject.id === 'math').questions.map(question => question.id), ['m-generated', 'm-lazy']);
    const concurrent = await Promise.all([content.ensureSubjectLoaded('english'), content.ensureSubjectLoaded('english')]);
    assert.deepEqual(concurrent, [true, true]);
    assert.equal(calls.filter(url => url.endsWith('/english/index.json')).length, 1);
    assert.deepEqual(content.subjects.find(subject => subject.id === 'english').questions.map(question => question.id), ['e-lazy']);
    assert.equal(content.isSubjectLoaded('english'), true);
    assert.equal(await content.ensureAllOfficialContentLoaded(), true);
    assert.deepEqual(content.subjects.map(subject => subject.questions.map(question => question.id)), [['m-generated', 'm-lazy', 'gem-math'], ['e-lazy', 'gem-english'], ['gem-ukrainian', 'u-lazy'], ['gem-history', 'gem2-history', 'h-lazy']]);
    assert.equal(await content.ensureSubjectLoaded('english'), false);
  } finally {
    globalThis.fetch = originals.fetch;
    globalThis.document = originals.document;
  }
});
