import test from 'node:test';
import assert from 'node:assert/strict';
import {createSubjectsView} from '../app/views/subjects.js';
import {escapeHTML, escapeAttr, percent} from '../app/dom.js';
import {pluralUk} from '../app/model.js';

function setup() {
  const nodes = new Map();
  const $ = selector => {
    const id = selector.slice(1);
    if (!nodes.has(id)) nodes.set(id, {innerHTML: '', textContent: '', value: ''});
    return nodes.get(id);
  };
  const topic = {id: 'math.numbers', title: 'Числа <тема>', subjectId: 'math', subjectTitle: 'Математика', level: 'З нуля', requires: [], lesson: {}};
  const subject = {id: 'math', title: 'Математика <предмет>', icon: '∑', color: 'violet', topics: [topic], questions: []};
  const view = createSubjectsView({
    $, getContent: () => ({subjects: [subject]}), getSelectedSubject: () => 'math',
    getSession: () => ({mode: 'learn'}), subjectColors: {violet: '#9a81ff'}, glyphs: {math: 'math'},
    getMastery: () => ({n: 0, p: 0.5}), allTopics: () => [topic], getSubject: () => subject,
    confidenceLabel: () => ({text: 'ще немає спроб'}), pluralUk, percent,
    escapeHTML, escapeAttr, hasPurpose: () => false,
  });
  return {view, $};
}

test('subject cards are honest about missing progress and escaped content', () => {
  const {view, $} = setup();
  view.renderSubjectCards();
  // Claude 2026-11-17: технічне «0 з 18 тем мають 3+ відповіді» замінено зрозумілим поясненням; вигаданого відсотка як і раніше немає.
  assert.match($('#home-subjects').innerHTML, /Прогрес з’явиться після 3 відповідей у темі/);
  assert.match($('#home-subjects').innerHTML, /width:0%/);
  assert.match($('#home-subjects').innerHTML, /Математика &lt;предмет&gt;/);
  assert.match($('#subject-shortcuts').innerHTML, /Математика &lt;предмет&gt;/);
  assert.equal($('#subject-select').value, 'math');
});

test('topic list escapes title and never shows a made-up percent before three attempts', () => {
  const {view, $} = setup();
  view.renderTopics();
  assert.match($('#topic-map-title').textContent, /Математика/);
  assert.match($('#topic-list').innerHTML, /Числа &lt;тема&gt;/);
  assert.match($('#topic-list').innerHTML, /ще немає спроб/);
  assert.match($('#topic-list').innerHTML, />—</);
  assert.doesNotMatch($('#topic-list').innerHTML, /50%/);
});

test('topic map offers practice for a topic that has tasks, not only «Вчити з нуля»', () => {
  const nodes = new Map();
  const $ = selector => { const id = selector.slice(1); if (!nodes.has(id)) nodes.set(id, {innerHTML: '', textContent: '', value: ''}); return nodes.get(id); };
  const withTasks = {id: 'math.a', title: 'Дроби', subjectId: 'math', requires: [], lesson: {}};
  const empty = {id: 'math.b', title: 'Параметр', subjectId: 'math', requires: []};
  const subject = {id: 'math', title: 'Математика', icon: '∑', color: 'violet', topics: [withTasks, empty], questions: [{id: 'q1', topic: 'math.a'}]};
  const view = createSubjectsView({
    $, getContent: () => ({subjects: [subject]}), getSelectedSubject: () => 'math', getSession: () => ({mode: 'learn'}),
    subjectColors: {}, glyphs: {}, getMastery: () => ({n: 0, p: 0.5}), allTopics: () => [withTasks, empty], getSubject: () => subject,
    confidenceLabel: () => ({text: 'ще немає спроб'}), pluralUk, percent, escapeHTML, escapeAttr,
    hasPurpose: (question, purpose) => purpose === 'practice', isSubjectLoaded: () => true,
  });
  view.renderTopics();
  const html = $('#topic-list').innerHTML;
  assert.match(html, /data-practice-topic="math\.a"/);
  assert.doesNotMatch(html, /data-practice-topic="math\.b"/, 'no dead «Тренувати» for a topic without tasks');
});
