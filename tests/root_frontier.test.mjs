// Task 69: the root-frontier recommender in the app (topic level) and its use as the default outside the pilot.
import test from 'node:test';
import assert from 'node:assert/strict';
import {researchRecommendations, dashboardRecommendations} from '../app/recommenders.js';
import {normalizeRecommenderVariant, DEFAULT_RECOMMENDER} from '../app/model.js';
import {pilotVariant} from '../app/pilot.js';

const params = {p_init: 0.5, slip: 0.1, guess: 0.2, learn: 0.16};
const now = Date.UTC(2026, 10, 28);
// base → middle → top, plus an independent second base topic.
const topics = [
  {id: 'top', title: 'Top', requires: ['middle']},
  {id: 'middle', title: 'Middle', requires: ['base']},
  {id: 'base', title: 'Base', requires: []},
  {id: 'other', title: 'Other', requires: []},
];
const answers = (topic, pattern, start = 0) => [...pattern].map((mark, i) => (
  {id: `${topic}${start + i}`, topic, correct: mark === '1', mode: 'learn', timestamp: now - 3600_000 + start + i}));

test('with no answers the topics without prerequisites come first (the course-order effect)', () => {
  assert.deepEqual(researchRecommendations('root_frontier', topics, [], params, now, 2).sort(), ['base', 'other']);
});

test('once the base is known, its next topic becomes the likely root gap', () => {
  const ranked = researchRecommendations('root_frontier', topics, answers('base', '11'), params, now, 4);
  assert.ok(ranked.indexOf('middle') < ranked.indexOf('top'), ranked.join(','));
  assert.ok(ranked.indexOf('middle') < ranked.indexOf('base'), ranked.join(','));
});

test('a failed topic whose prerequisite is known outranks a failed topic whose prerequisite is not', () => {
  const attempts = [...answers('base', '11'), ...answers('middle', '00', 10), ...answers('top', '00', 20)];
  const ranked = researchRecommendations('root_frontier', topics, attempts, params, now, 4);
  assert.equal(ranked[0], 'middle');
  assert.ok(ranked.indexOf('top') > ranked.indexOf('middle'));
});

test('home cards work with the new variant and every recommended topic gets a reason', () => {
  const cards = dashboardRecommendations('root_frontier', topics, answers('base', '10'), params, now, 3);
  assert.equal(cards.length, 3);
  assert.ok(cards.every(card => typeof card.reason === 'string' && card.reason.length > 0));
});

test('root_frontier is the default outside the pilot; pilot arms are unchanged', () => {
  assert.equal(DEFAULT_RECOMMENDER, 'root_frontier');
  assert.equal(normalizeRecommenderVariant(undefined), 'root_frontier');
  assert.equal(normalizeRecommenderVariant('root_frontier'), 'root_frontier');
  for (const code of ['P01', 'P02', 'P17', 'P42']) assert.ok(['frequency', 'bkt_graph'].includes(pilotVariant(code)));
});
