import test from 'node:test';
import assert from 'node:assert/strict';
import {parsePilotFile, mergeBundles, classOverview, participantDetails, overviewCsv, csvCell, heatLevel, catalogFromContent} from '../app/teacher/teacher_core.js';

const exportFile = (code, attempts, events = []) => JSON.stringify({format: 'vektor-pilot', version: 1, participantId: code, exportedAt: '2026-11-17T10:00:00Z', variant: 'bkt_graph', attempts, recommendationEvents: events});
const attempt = (id, skill, correct, day, extra = {}) => ({id, subject_id: 'math', topic_id: 'math.linear_equations', question_id: `q${id}`, skill_ids: [skill], correct, seconds: 30, timestamp_utc: `2026-11-${day}T09:00:00.000Z`, mode: 'learn', error_type_id: correct ? '' : 'math.sign', misconception_id: '', ...extra});

test('rejects files that are not pilot exports, with a readable reason', () => {
  assert.match(parsePilotFile('', 'a.json').error, /порожній/);
  assert.match(parsePilotFile('{', 'a.json').error, /не JSON/);
  assert.match(parsePilotFile('{"format":"other"}', 'a.json').error, /не експорт пілоту/);
  assert.match(parsePilotFile(JSON.stringify({format: 'vektor-pilot', version: 2, participantId: 'P01'}), 'a.json').error, /версія/);
  assert.match(parsePilotFile(JSON.stringify({format: 'vektor-pilot', version: 1, participantId: '<img src=x>'}), 'a.json').error, /коду учасника/);
});

test('merges repeated exports of one participant without double-counting attempts', () => {
  const first = parsePilotFile(exportFile('P01', [attempt('a1', 's1', 1, '10'), attempt('a2', 's1', 0, '11')]), 'f1').bundle;
  const second = parsePilotFile(exportFile('P01', [attempt('a2', 's1', 0, '11'), attempt('a3', 's2', 1, '12')]), 'f2').bundle;
  const other = parsePilotFile(exportFile('P02', [attempt('b1', 's1', 1, '12')]), 'f3').bundle;
  const merged = mergeBundles([first, second, other]);
  assert.deepEqual(merged.map(row => row.participantId), ['P01', 'P02']);
  assert.equal(merged[0].attempts.length, 3);
  assert.deepEqual(merged[0].attempts.map(row => row.id), ['a1', 'a2', 'a3']);
});

test('class overview counts days, weakest topics first, heat cells and top error types', () => {
  const people = mergeBundles([
    parsePilotFile(exportFile('P01', [attempt('a1', 's1', 1, '10'), attempt('a2', 's1', 0, '10'), attempt('a3', 's2', 1, '11', {topic_id: 'math.functions'})],
      [{id: 'e1', timestamp: 1, action: 'shown', shownTopicIds: ['math.functions']}]), 'f').bundle,
    parsePilotFile(exportFile('P02', [attempt('b1', 's1', 0, '11')]), 'g').bundle,
  ]);
  const catalog = {topics: {'math.linear_equations': 'Лінійні рівняння', 'math.functions': 'Функції'}, skills: {s1: 'Перенесення', s2: 'Графік'}, errorTypes: {'math.sign': 'Помилка в знаку'}};
  const overview = classOverview(people, catalog);
  assert.equal(overview.participantCount, 2);
  assert.equal(overview.attemptCount, 4);
  assert.deepEqual(overview.days, [{date: '2026-11-10', count: 2}, {date: '2026-11-11', count: 2}]);
  assert.equal(overview.topics[0].title, 'Лінійні рівняння');
  assert.equal(overview.topics[0].rate, 1 / 3);
  assert.deepEqual(overview.heat.P01.s1, {n: 2, rate: 0.5});
  assert.equal(overview.heat.P02.s2, undefined);
  assert.deepEqual(overview.topErrorTypes, [{id: 'math.sign', title: 'Помилка в знаку', count: 2}]);
  assert.deepEqual(overview.topRecommended, [{id: 'math.functions', title: 'Функції', count: 1}]);
  const card = participantDetails(people[0], catalog);
  assert.equal(card.attemptCount, 3);
  assert.equal(card.skills[0].title, 'Перенесення');
  assert.equal(card.recentRecommendations[0].topics[0], 'Функції');
});

test('heat map hides cells with too little data instead of showing a misleading colour', () => {
  assert.equal(heatLevel(undefined), null);
  assert.equal(heatLevel({n: 1, rate: 1}), null);
  assert.equal(heatLevel({n: 4, rate: 0}), 0);
  assert.equal(heatLevel({n: 4, rate: 1}), 4);
});

test('CSV export neutralises spreadsheet formulas and keeps Cyrillic readable', () => {
  assert.equal(csvCell('=HYPERLINK("x")'), '"\'=HYPERLINK(""x"")"');
  assert.equal(csvCell('-1'), '"\'-1"');
  const people = mergeBundles([parsePilotFile(exportFile('P01', [attempt('a1', 's1', 1, '10')]), 'f').bundle]);
  const csv = overviewCsv(people, {skills: {s1: 'Перенесення доданків'}});
  assert.ok(csv.startsWith('﻿"participant_id"'));
  assert.match(csv, /"P01","s1","Перенесення доданків","1","1.00"/);
});

test('catalog reads Ukrainian titles from the content file shape', () => {
  const catalog = catalogFromContent({subjects: [{topics: [{id: 't', title: 'Тема'}]}], math_skills: [{id: 's', title_uk: 'Навичка'}], error_types: [{id: 'e', title: 'Тип'}]});
  assert.deepEqual(catalog, {topics: {t: 'Тема'}, skills: {s: 'Навичка'}, errorTypes: {e: 'Тип'}, misconceptions: {}});
  // Skill-graph and generator titles replace raw ids such as math.skill.biquadratic_equation.
  const full = catalogFromContent({}, {skillGraph: {nodes: [{id: 'math.skill.x', title_uk: 'біквадратні рівняння'}]}, mathItems: {misconceptions: [{id: 'misconception.math.y', title_uk: 'Пропуск доданка'}]}});
  assert.equal(full.skills['math.skill.x'], 'Біквадратні рівняння');
  assert.equal(full.misconceptions['misconception.math.y'], 'Пропуск доданка');
});

test('teacher view never uses innerHTML with file data', async () => {
  const {readFile} = await import('node:fs/promises');
  const source = await readFile(new URL('../app/teacher/teacher_view.js', import.meta.url), 'utf8');
  assert.doesNotMatch(source, /innerHTML|insertAdjacentHTML/);
});
