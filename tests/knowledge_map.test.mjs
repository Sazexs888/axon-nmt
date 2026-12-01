import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {layoutTopicGraph, topicStatus, readyTopics, MASTERED_P} from '../app/views/knowledge_map.js';

const topics = [
  {id: 'a', requires: []},
  {id: 'b', requires: ['a']},
  {id: 'c', requires: ['a', 'b']},
  {id: 'd', requires: []},
  {id: 'e', requires: ['outside-subject']},
];

test('layers follow the longest prerequisite chain', () => {
  const {layers, edges} = layoutTopicGraph(topics);
  assert.deepEqual(layers, [['a', 'd', 'e'], ['b'], ['c']]);
  assert.deepEqual(edges, [['a', 'b'], ['a', 'c'], ['b', 'c']]);
});

test('a cycle in draft data does not hang and still places every topic', () => {
  const {layers} = layoutTopicGraph([{id: 'x', requires: ['y']}, {id: 'y', requires: ['x']}]);
  assert.deepEqual(layers.flat().sort(), ['x', 'y']);
});

test('status uses the same mastery rule as the recommender (≥ 3 answers, p ≥ 0.8)', () => {
  assert.equal(topicStatus({p: 0.25, n: 0}), 'unseen');
  assert.equal(topicStatus({p: 0.95, n: 2}), 'learning');
  assert.equal(topicStatus({p: MASTERED_P, n: 3}), 'mastered');
  assert.equal(topicStatus({p: 0.3, n: 4}), 'weak');
  assert.equal(topicStatus({p: 0.6, n: 5}), 'learning');
});

test('ready topics: prerequisites all mastered, or a started root', () => {
  const mastery = {a: {p: 0.9, n: 4}, b: {p: 0.4, n: 1}, c: {p: 0.25, n: 0}, d: {p: 0.9, n: 3}, e: {p: 0.25, n: 0}};
  const ready = readyTopics(topics, id => mastery[id]);
  // b: its only prerequisite a is mastered. e/d: roots — e unseen (not flagged), d mastered.
  assert.deepEqual([...ready].sort(), ['b']);
  const started = readyTopics(topics, id => (id === 'e' ? {p: 0.4, n: 1} : mastery[id]));
  assert.deepEqual([...started].sort(), ['b', 'e']);
});

test('every real subject graph lays out without losing topics', () => {
  const seed = JSON.parse(readFileSync(new URL('../data/seed_content.json', import.meta.url), 'utf8'));
  for (const subject of seed.subjects) {
    const {layers} = layoutTopicGraph(subject.topics);
    assert.equal(layers.flat().length, subject.topics.length, subject.id);
  }
});
