// Every question the app can show must have a key the scorer accepts.
// Loads the real content through the production loader (all lazy packs included).
import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync, existsSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import {scoreAnswer, questionType} from '../app/model.js';

const root = fileURLToPath(new URL('..', import.meta.url)).replace(/\/$/, '');
const readJson = path => JSON.parse(readFileSync(root + path, 'utf8'));

async function loadEverything() {
  const original = {fetch: globalThis.fetch, document: globalThis.document, warn: console.warn};
  globalThis.document = {baseURI: 'http://localhost/app/'};
  globalThis.fetch = async url => {
    const path = root + new URL(String(url), globalThis.document.baseURI).pathname;
    if (!existsSync(path)) return {ok: false, status: 404, json: async () => ({})};
    return {ok: true, json: async () => JSON.parse(readFileSync(path, 'utf8'))};
  };
  console.warn = () => {};
  try {
    const {loadApplicationContent} = await import('../app/content_loader.js');
    const content = await loadApplicationContent();
    await content.ensureAllOfficialContentLoaded();
    for (const subject of ['math', 'english', 'ukrainian', 'history']) {
      await content.ensureGeminiPack2Subject(subject);
      await content.ensureVektor1Subject(subject);
    }
    if (existsSync(root + '/data/generated/gemini/manifest.json')) {
      const manifest = readJson('/data/generated/gemini/manifest.json');
      for (const [subject, entry] of Object.entries(manifest.subjects || {})) {
        if (typeof entry !== 'object' || !entry.index) continue;
        const index = readJson(`/data/generated/gemini/${entry.index}`);
        for (const topic of Object.keys(index.chunks)) await content.ensureGeminiPack2Topic(subject, topic);
      }
    }
    return content;
  } finally {
    globalThis.fetch = original.fetch;
    globalThis.document = original.document;
    console.warn = original.warn;
  }
}

function problemsOf(question) {
  const problems = [];
  const type = questionType(question);
  const keyAccepted = response => scoreAnswer(question, response).correct;
  if (!String(question.prompt ?? '').trim()) problems.push('empty prompt');
  if (type === 'single_choice' || type === 'cloze_choice') {
    const choices = question.choices || [];
    if (choices.length < 2) problems.push('fewer than 2 choices');
    else if (!Number.isInteger(question.answer) || question.answer < 0 || question.answer >= choices.length) problems.push('key out of range');
    else if (!keyAccepted(question.answer)) problems.push('key rejected');
    const normalized = choices.map(choice => String(choice).replace(/\s+/g, ' ').trim());
    if (new Set(normalized).size !== normalized.length) problems.push('duplicate choices');
  } else if (type === 'multiple_choice') {
    const key = Array.isArray(question.answer) ? question.answer : [];
    if (!key.length || new Set(key).size !== key.length || key.some(i => i < 0 || i >= (question.choices || []).length)) problems.push('invalid key');
    else if (!keyAccepted(key)) problems.push('key rejected');
  } else if (type === 'matching') {
    const key = question.answer && typeof question.answer === 'object' ? Object.values(question.answer).map(Number) : [];
    if (!key.length || key.some(i => !Number.isInteger(i) || i < 0 || i >= (question.right || []).length)) problems.push('invalid key');
    else if (new Set(key).size !== key.length) problems.push('repeated right option');
    if ((question.left || []).length !== key.length) problems.push('left/key length differ');
    const response = Array.isArray(question.answer) ? {...question.answer} : question.answer;
    if (key.length && !keyAccepted(response)) problems.push('key rejected');
  } else if (type === 'ordering') {
    const items = question.items || [];
    const key = Array.isArray(question.answer) ? question.answer.map(Number) : [];
    if (key.length !== items.length || new Set(key).size !== key.length || key.some(i => i < 0 || i >= items.length)) problems.push('invalid order key');
  } else if (type === 'short_answer') {
    if (question.answer === undefined || question.answer === null || !String(question.answer).trim()) problems.push('no key');
    else if (!keyAccepted(question.answer)) problems.push('key rejected');
  } else problems.push(`unknown type ${type}`);
  const text = JSON.stringify([question.prompt, question.choices, question.left, question.right, question.items]);
  if ((text.match(/(?<!\\)\$/g) || []).length % 2) problems.push('unbalanced $');
  return problems;
}

test('every loadable question has a valid key accepted by the scorer', async () => {
  const content = await loadEverything();
  const questions = content.subjects.flatMap(subject => subject.questions);
  assert.ok(questions.length > 100, 'content did not load');
  const failures = questions.flatMap(q => problemsOf(q).map(problem => `${q.id}: ${problem}`));
  assert.deepEqual(failures, [], `${failures.length} broken questions`);
});
