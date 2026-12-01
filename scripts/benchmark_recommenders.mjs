import fs from 'node:fs';
import {performance} from 'node:perf_hooks';
import {dashboardRecommendations, researchRecommendations} from '../app/recommenders.js';

const root = new URL('../', import.meta.url);
const content = JSON.parse(fs.readFileSync(new URL('data/seed_content.json', root), 'utf8'));
const topics = content.subjects.find(row => row.id === 'math').topics;
const skills = content.math_skills;
const params = content.models.bkt;
const now = Date.now();
const attempts = Array.from({length: 5000}, (_, index) => ({
  id: `bench-${index}`, topic: topics[index % topics.length].id,
  skills: [skills[index % skills.length].id], timestamp: now - (index % 30) * 86_400_000,
  mode: 'learn', correct: index % 3 !== 0,
}));

function measure(label, fn, iterations = 30) {
  for (let index = 0; index < 5; index++) fn();
  const start = performance.now();
  for (let index = 0; index < iterations; index++) fn();
  const average = (performance.now() - start) / iterations;
  return {label, average_ms: Number(average.toFixed(3)), iterations, attempts: attempts.length};
}

const results = [
  measure('bkt', () => researchRecommendations('bkt', topics, attempts, params, now)),
  measure('bkt_graph', () => researchRecommendations('bkt_graph', topics, attempts, params, now)),
  measure('bkt_skill_graph', () => researchRecommendations('bkt_skill_graph', topics, attempts, params, now, 3, skills)),
  measure('dashboard_bkt_graph', () => dashboardRecommendations('bkt_graph', topics, attempts, params, now)),
];
console.log(JSON.stringify({synthetic: true, node: process.version, results}, null, 2));
if (results.some(row => row.average_ms > 50)) process.exitCode = 1;
