// Bayesian Knowledge Tracing for the browser client. Pure functions, no DOM.
// Formulas mirror backend/app/engine.py; parameters come ONLY from
// data/seed_content.json → models.bkt. There is deliberately no fallback copy of
// the numbers here: missing parameters are an explicit error.
import {attemptsWord} from './plural.js';

const BKT_KEYS = Object.freeze(['version', 'p_init', 'slip', 'guess', 'learn']);

export const RECOMMENDER_VARIANTS = Object.freeze(['fixed', 'frequency', 'bkt', 'bkt_graph', 'root_frontier']);
// Default for learners outside the pilot (task 69): root_frontier won all four pre-registered synthetic tests
// (docs/research/root-frontier). Pilot participants keep the arm assigned by pilotVariant().
export const DEFAULT_RECOMMENDER = 'root_frontier';
export const normalizeRecommenderVariant = value => RECOMMENDER_VARIANTS.includes(value) ? value : DEFAULT_RECOMMENDER;

export const clamp01 = value => Math.min(1, Math.max(0, value));

/** Validate and freeze models.bkt from loaded content; throws if anything is missing. */
export function bktParamsFrom(content) {
  const raw = content?.models?.bkt;
  if (!raw) throw new Error('models.bkt відсутній у контенті');
  const missing = BKT_KEYS.filter(key => !(key in raw));
  if (missing.length) throw new Error(`models.bkt: немає полів ${missing.join(', ')}`);
  for (const key of BKT_KEYS.slice(1)) {
    if (typeof raw[key] !== 'number' || !(raw[key] > 0 && raw[key] < 1)) throw new Error(`models.bkt.${key} має бути числом у (0, 1)`);
  }
  return Object.freeze(Object.fromEntries(BKT_KEYS.map(key => [key, raw[key]])));
}

export function requireParams(params) {
  if (!params || typeof params.p_init !== 'number') throw new Error('Параметри BKT не передані (див. bktParamsFrom)');
  return params;
}

/** Posterior after one observed answer, followed by one learning transition. */
export function bktUpdate(prior, correct, params) {
  const p = clamp01(Number(prior));
  const {slip, guess, learn} = requireParams(params);
  const likelihoodKnown = correct ? 1 - slip : slip;
  const likelihoodUnknown = correct ? guess : 1 - guess;
  const evidence = p * likelihoodKnown + (1 - p) * likelihoodUnknown;
  const posterior = evidence ? p * likelihoodKnown / evidence : p;
  return clamp01(posterior + (1 - posterior) * learn);
}

/** Probability of a correct answer given the current mastery estimate. */
export const bktPredict = (prior, params) => {
  const {slip, guess} = requireParams(params);
  return prior * (1 - slip) + (1 - prior) * guess;
};

const timestampOf = attempt => Number(attempt?.timestamp) || 0;

/**
 * Replay attempts into per-topic mastery states.
 * Attempts may arrive in any order (the store keeps them newest first): they are
 * replayed chronologically; equal timestamps keep their stored relative order
 * reversed, which reproduces the historical "oldest stored last" convention.
 */
export function replayAttempts(attempts, params) {
  requireParams(params);
  const chronological = [...(Array.isArray(attempts) ? attempts : [])].reverse()
    .map((attempt, index) => ({attempt, index}))
    .sort((a, b) => timestampOf(a.attempt) - timestampOf(b.attempt) || a.index - b.index)
    .map(row => row.attempt);
  const mastery = {};
  for (const attempt of chronological) applyAttempt(mastery, attempt, params);
  return mastery;
}

/** Weight of an answer given after a hint/reference: evidence of learning, but weaker than unaided recall. */
export const ASSISTED_CORRECT_WEIGHT = 0.65;

/**
 * The single rule for folding one attempt into mastery: the topic and every skill
 * tag of the question. Used both for a live answer and for replaying history,
 * so the estimate after a reload equals the estimate before it.
 */
export function applyAttempt(mastery, attempt, params) {
  if (!attempt || typeof attempt.topic !== 'string') return mastery;
  const correct = Boolean(attempt.correct);
  const weaken = Boolean(attempt.assisted) && correct;
  const update = id => {
    const old = mastery[id] || {p: params.p_init, n: 0};
    const next = bktUpdate(old.p, correct, params);
    mastery[id] = {p: weaken ? old.p * (1 - ASSISTED_CORRECT_WEIGHT) + next * ASSISTED_CORRECT_WEIGHT : next, n: old.n + 1, version: params.version};
  };
  update(attempt.topic);
  for (const skill of new Set(Array.isArray(attempt.skills) ? attempt.skills : [])) if (typeof skill === 'string' && skill !== attempt.topic) update(skill);
  return mastery;
}

/**
 * Describe the evidence behind an estimate. The number of attempts is shown as an
 * observed count, not as statistical confidence: the thresholds are not calibrated,
 * so every estimate is labelled «попередня оцінка».
 */
export function confidenceLabel(observations) {
  const n = observations || 0;
  if (!n) return {level: 'none', observations: 0, text: 'ще немає спроб'};
  return {level: n < 3 ? 'few' : 'some', observations: n, text: `${n} ${attemptsWord(n)} · попередня оцінка`};
}
