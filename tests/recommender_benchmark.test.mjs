import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {performance} from 'node:perf_hooks';
import {researchRecommendations} from '../app/recommenders.js';

test('skill-graph recommendations stay under 50 ms with 5000 synthetic attempts', () => {
  const content = JSON.parse(fs.readFileSync(new URL('../data/seed_content.json', import.meta.url), 'utf8'));
  const topics = content.subjects.find(row => row.id === 'math').topics;
  const skills = content.math_skills;
  const now = Date.now();
  const attempts = Array.from({length: 5000}, (_, index) => ({
    id: `benchmark-${index}`, topic: topics[index % topics.length].id,
    skills: [skills[index % skills.length].id], timestamp: now - (index % 30) * 86_400_000,
    mode: 'learn', correct: index % 3 !== 0,
  }));
  for (let i = 0; i < 5; i++) researchRecommendations('bkt_skill_graph', topics, attempts, content.models.bkt, now, 3, skills);
  const start = performance.now();
  for (let i = 0; i < 10; i++) researchRecommendations('bkt_skill_graph', topics, attempts, content.models.bkt, now, 3, skills);
  const meanMs = (performance.now() - start) / 10;
  assert.ok(meanMs < 50, `5000-attempt bkt_skill_graph average ${meanMs.toFixed(1)}ms exceeds 50ms`);
});
