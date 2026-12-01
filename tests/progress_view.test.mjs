import test from 'node:test';
import assert from 'node:assert/strict';
import {createProgressView} from '../app/views/progress.js';
import {escapeHTML, escapeAttr, percent, emptyStateMarkup} from '../app/dom.js';
import {pluralUk} from '../app/model.js';

function setup(state) {
  const nodes = new Map();
  const $ = selector => {
    const id = selector.slice(1);
    if (!nodes.has(id)) nodes.set(id, {innerHTML: '', attributes: {}, setAttribute(name, value) { this.attributes[name] = value; }});
    return nodes.get(id);
  };
  const topic = {id: 'math.numbers', title: 'Числа <приклад>', subjectId: 'math', subjectTitle: 'Математика'};
  const view = createProgressView({
    $, getState: () => state, getContent: () => ({subjects: [{id: 'math'}]}), emptyStateMarkup,
    allTopics: () => [topic], getMastery: () => state.mastery || {n: state.attempts.length, p: 0.5},
    confidenceLabel: () => ({text: 'попередньо'}), percent, escapeHTML, escapeAttr,
    pluralUk, activitySummary: () => ({streak: 0}), topicById: id => id === topic.id ? topic : null,
    getSubject: id => id === 'math' ? {title: 'Математика'} : null,
  });
  return {view, $};
}

test('progress view shows no made-up mastery before attempts', () => {
  const {view, $} = setup({attempts: [], studyEvents: [], hypotheses: [], cardSchedule: {}});
  view.renderMastery();
  assert.match($('#mastery-list').innerHTML, /карта тем/);
});

test('progress view keeps early mastery provisional and escapes topic titles', () => {
  const {view, $} = setup({attempts: [{topic: 'math.numbers'}], studyEvents: [], hypotheses: [], cardSchedule: {}});
  view.renderMastery();
  // Claude 2026-11-17: було «1 відповіді» (помилка узгодження); тепер число узгоджується через pluralUk.
  assert.match($('#mastery-list').innerHTML, /1 відповідь — ще замало даних/);
  assert.match($('#mastery-list').innerHTML, /Числа &lt;приклад&gt;/);
  assert.doesNotMatch($('#mastery-list').innerHTML, /Числа <приклад>/);
});

test('activity view renders an accessible twelve-week summary and activity history', () => {
  const {view, $} = setup({attempts: [{topic: 'math.numbers', subject: 'math', correct: true, timestamp: Date.now()}], studyEvents: [], hypotheses: [], cardSchedule: {}});
  view.renderActivityAndAchievements();
  assert.equal($('#activity-heatmap').innerHTML.match(/class="heat-cell/g).length, 84);
  assert.match($('#activity-heatmap').attributes['aria-label'], /Календар активності за 12 тижнів/);
  view.renderHistory();
  assert.match($('#attempt-history').innerHTML, /Числа &lt;приклад&gt;/);
});
