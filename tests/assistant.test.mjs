import test from 'node:test';
import assert from 'node:assert/strict';
import {makeOfflineAssistant} from '../app/assistant/explainer.js';

const question = {hint:'Знайди спільний знаменник.', explanation:{idea:'Зведи дроби до спільного знаменника.', steps:['Помнож знаменники.'], wrong_options:['Помилка знака.']}};

test('offline assistant gives only guiding prompts before the first attempt', () => {
  const answer = makeOfflineAssistant(question, 0, false);
  assert.equal(answer.start, question.hint);
  assert.doesNotMatch(answer.more, /Помнож знаменники/);
  assert.doesNotMatch(answer.simple, /Зведи дроби/);
  assert.match(answer.full, /після твоєї спроби/);
});

test('offline assistant unlocks concrete steps after an attempt', () => {
  const answer = makeOfflineAssistant(question, 0, true);
  assert.match(answer.more, /Помнож знаменники/);
  assert.match(answer.simple, /Зведи дроби/);
  assert.match(answer.wrong, /Помилка знака/);
});

import fs from 'node:fs';
// app.js was split into modules in task 66; appSource() reads all of them (see tests/app_source.mjs).
import {appSource} from './app_source.mjs';

test('assisted answers are marked, scored separately, and weighted lower in BKT', () => {
  const source = appSource();
  assert.match(source, /assisted:\s*Boolean\(assisted\)/);
  assert.match(source, /selfScore:\s*assisted \? 0/);
  // BKT weighting of assisted answers lives in core/bkt.js applyAttempt (behavioural test in core_refactor.test.mjs).
  // Task 66: shared app state is read through ctx in the split modules, so `bkt` may appear as `ctx.bkt`.
  assert.match(source, /applyAttempt\(scratch, \{topic: question\.topic, skills: questionSkills, correct, assisted\}, (?:ctx\.)?bkt\)/);
  assert.match(source, /if \(!pick\.assisted\) selfScore \+= result\.score/);
});

test('help controls mark the current response as assisted', () => {
  const source = appSource();
  assert.match(source, /session\.helpUsed\s*=\s*true/);
  // Task 66: `session` is read through ctx in the split modules.
  assert.match(source, /assisted:\s*Boolean\((?:ctx\.)?session\.helpUsed\)/);
});

test('pet menu exposes stepwise help without revealing an exam answer early', () => {
  const html = fs.readFileSync(new URL('../app/index.html', import.meta.url), 'utf8');
  const pet = fs.readFileSync(new URL('../app/assistant/pet.js', import.meta.url), 'utf8');
  assert.match(html, /data-pet-help/);
  assert.match(html, /data-pet-hint/);
  assert.match(html, /data-pet-reference/);
  assert.match(html, /data-pet-ai/);
  assert.match(html, /data-pet-disable/);
  assert.match(pet, /if \(!attempted\) parts\.push/);
  assert.match(pet, /data-pet-next-step/);
  assert.match(pet, /renderMathIn\(explanation\)/);
  assert.match(pet, /Що питають і що дано/);
  assert.match(pet, /Типова пастка/);
  assert.match(pet, /distractor_notes/);
});

test('BYOK helper is opt-in, blocks pre-attempt/exam requests, and never uses proxy', () => {
  const html = fs.readFileSync(new URL('../app/index.html', import.meta.url), 'utf8');
  const ai = fs.readFileSync(new URL('../app/assistant/ai.js', import.meta.url), 'utf8');
  assert.match(html, /connect-src[^\"]*https:\/\/api\.anthropic\.com/);
  assert.match(html, /id="ai-consent"/);
  assert.match(ai, /if \(exam \|\| !attempted \|\| !settings\.enabled/);
  assert.match(ai, /settings\.consent/);
  assert.match(ai, /https:\/\/api\.anthropic\.com\/v1\/messages/);
  assert.doesNotMatch(ai, /proxy|localhost|innerHTML/);
});

test('Gemini pet persistence supports free percentage positions and edge snapping', () => {
  const source = fs.readFileSync(new URL('../app/assistant/pets/pet.js', import.meta.url), 'utf8');
  assert.match(source, /JSON\.parse\(val\)/);
  assert.match(source, /corner\.x \* rect\.width/);
  assert.match(source, /nearLeft|nearRight|nearTop|nearBottom/);
  assert.match(source, /saveCorner\(currentCorner\)/);
});

test('pet settings expose enabled, scale, style and opacity controls', () => {
  const html = fs.readFileSync(new URL('../app/index.html', import.meta.url), 'utf8');
  const pet = fs.readFileSync(new URL('../app/assistant/pet.js', import.meta.url), 'utf8');
  for (const id of ['pet-enabled','pet-scale','pet-opacity','pet-style','pet-remember-position','pet-reset-settings']) assert.match(html, new RegExp(id));
  assert.match(pet, /vektor:pet-settings/);
  assert.match(pet, /instance\.setScale/);
  assert.match(pet, /instance\.setRenderMode/);
  assert.match(pet, /vector_pet_positions_v2/);
  assert.match(pet, /rememberPosition = settings\.rememberPosition !== false/);
  assert.match(pet, /currentPage = e\.detail\?\.page/);
});

test('pet widget keeps the bubble attached and is inert in exam mode', () => {
  const html = fs.readFileSync(new URL('../app/index.html', import.meta.url), 'utf8');
  const pet = fs.readFileSync(new URL('../app/assistant/pet.js', import.meta.url), 'utf8');
  assert.match(html, /data-pet-widget[^>]*tabindex="0"/);
  assert.match(html, /data-pet-bubble[^>]*aria-live="polite"/);
  assert.match(html, /role="menu"/);
  assert.match(pet, /pet\.inert = pet\.hidden/);
  assert.match(pet, /host\.addEventListener\('pointerdown', onOuterDown, true\)/);
  assert.match(pet, /setOuterPosition/);
  assert.match(pet, /ArrowLeft/);
});

test('stepwise pet review reuses the sourced task image and opens the matching reference', () => {
  const html = fs.readFileSync(new URL('../app/index.html', import.meta.url), 'utf8');
  const pet = fs.readFileSync(new URL('../app/assistant/pet.js', import.meta.url), 'utf8');
  const focus = fs.readFileSync(new URL('../app/focus_tools.js', import.meta.url), 'utf8');
  assert.match(html, /data-pet-figure/);
  assert.match(html, /Відкрити в довіднику/);
  assert.match(pet, /question-stimulus svg/);
  assert.match(pet, /currentQuestion\?\.illustration_svg/);
  assert.match(pet, /figure_highlight_index/);
  assert.match(pet, /currentQuestion\?\.timeline/);
  assert.match(focus, /window\.vektorOpenReference = openReference/);
});

test('reference drawer loads merged offline banks and builds tables with DOM', () => {
  const focus = fs.readFileSync(new URL('../app/focus_tools.js', import.meta.url), 'utf8');
  assert.match(focus, /data\/reference\/history\.json/);
  assert.match(focus, /loadGeminiReference/);
  assert.match(focus, /document\.createElement\('table'\)/);
  assert.match(focus, /cellNode\.textContent/);
});

test('profile-only RGB controls do not abort startup on other pages', () => {
  const app = appSource();
  assert.match(app, /\$\('#custom-accent'\)\?\.addEventListener/);
  assert.match(app, /\$\('#reset-custom-accent'\)\?\.addEventListener/);
});
