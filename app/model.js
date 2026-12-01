// Public facade of the learner core. Pure functions only (no DOM), so the same
// code runs in the browser and in Node tests.
//
// The implementation lives in small cohesive modules under app/core/; this file
// keeps the historical import path stable for app.js, views and tests.
//   core/bkt.js        — Bayesian Knowledge Tracing, mastery replay, labels
//   core/scoring.js    — scoring and display of every НМТ response type
//   core/purposes.js   — question purposes and sampling
//   core/srs.js        — flashcard spaced repetition
//   core/hypotheses.js — prerequisite checks (never a diagnosis)
//   core/mistakes.js   — error log queries
//   core/planner.js    — weekly plan
//   core/search.js     — offline search
//   core/backup.js     — backup, CSV export, participant ids
//   core/activity.js   — streak and weekly minutes
//   core/graph.js      — prerequisite graph checks
//   core/plural.js     — Ukrainian plural forms
export * from './core/plural.js';
export * from './core/bkt.js';
export * from './core/scoring.js';
export * from './core/purposes.js';
export * from './core/srs.js';
export * from './core/hypotheses.js';
export * from './core/mistakes.js';
export * from './core/planner.js';
export * from './core/search.js';
export * from './core/backup.js';
export * from './core/activity.js';
export * from './core/graph.js';
