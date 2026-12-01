import test from 'node:test';
import assert from 'node:assert/strict';
import {createSubjectHubView} from '../app/views/subject_hub.js';

function setup() {
  const elements = Object.fromEntries(['subject-hub-eyebrow', 'subject-hub-title', 'subject-hub-copy', 'subject-hub-map-title', 'subject-hub-grid'].map(id => [id, {textContent: '', innerHTML: ''}]));
  const pluralUk = (count, forms) => forms[count === 1 ? 0 : count < 5 ? 1 : 2];
  return {elements, view: createSubjectHubView({$: id => elements[id.slice(1)], escapeHTML: value => String(value).replaceAll('&', '&amp;').replaceAll('<', '&lt;'), escapeAttr: value => String(value).replaceAll('"', '&quot;'), pluralUk, subjectColors: {blue: '#78a9ff'}, glyphs: {english: 'glyph-blue'}})};
}

test('subject hub shows only years with official questions and counts them per year', () => {
  const {elements, view} = setup();
  view.render({id: 'english', title: 'Англійська мова', color: 'blue', topics: [], questions: [
    {format_year: 2024, source: 'ucocyao-nmt-2024-english-demo'},
    {format_year: 2024, source: 'ucocyao-nmt-2024-english-demo'},
    {format_year: 2026, source: 'ucocyao-nmt-2026-english-demo'},
    {format_year: 2026, source: 'seed-content'},
  ]});
  assert.match(elements['subject-hub-title'].textContent, /Англійська/);
  assert.match(elements['subject-hub-grid'].innerHTML, /Завдання 2024 року/);
  assert.match(elements['subject-hub-grid'].innerHTML, /2 офіційні завдання/);
  assert.match(elements['subject-hub-grid'].innerHTML, /1 офіційне завдання/);
  assert.doesNotMatch(elements['subject-hub-grid'].innerHTML, /3 офіційн/, 'seed questions are not counted as official');
  // The course exists (draft lessons): its tile is an active destination, not «coming soon».
  assert.doesNotMatch(elements['subject-hub-grid'].innerHTML, /data-hub-action="course"[^>]*disabled/);
});

test('subject hub escapes content and keeps all subject destinations visible', () => {
  const {elements, view} = setup();
  view.render({id: 'english', title: '<script>Предмет</script>', color: 'blue', topics: [], questions: []});
  assert.equal(elements['subject-hub-title'].textContent, '<script>Предмет</script>');
  for (const action of ['course', 'topics', 'errors', 'weak', 'exam', 'cards', 'summaries', 'progress']) {
    assert.match(elements['subject-hub-grid'].innerHTML, new RegExp(`data-hub-action="${action}"`));
  }
});
