// Research recommenders. Pure functions mirrored in backend/app/recommenders.py;
// the shared fixture test (tests/model.test.mjs) keeps both rankings identical.
//
// Lesson checks and diagnostics are genuine observations for mastery. Exam scores
// stay out of the research recommender to avoid feedback from the fixed demo pool.
import {FORMS, countUk} from './core/plural.js';

export const ALLOWED_RESEARCH_MODES = Object.freeze(['learn', 'mistakes', 'random20', 'topicQuiz', 'placement', 'lesson', 'diagnostic']);
export const RECOMMENDER_WINDOW_MS = 30 * 86400000;
export const GRAPH_DECAY = 0.68;
export const REVIEW_INTERVAL_DAYS = Object.freeze([3, 7, 14]);
const DAY_MS = 86400000;
const MAX_PROPAGATION_DEPTH = 8;
const MASTERY_STREAK = 3;
const MASTERY_P = 0.8;

// ---------- shared helpers ----------

const isResearchAttempt = attempt => ALLOWED_RESEARCH_MODES.includes(attempt?.mode);
const ageOf = (attempt, nowMs) => Number(nowMs) - Number(attempt.timestamp || 0);
const isRecent = (attempt, nowMs) => {
  const age = ageOf(attempt, nowMs);
  return age >= 0 && age <= RECOMMENDER_WINDOW_MS;
};

/** Attempts in time order; ties are broken by id so the replay is deterministic. */
const chronological = attempts => [...attempts].sort((a, b) =>
  Number(a.timestamp) - Number(b.timestamp) || String(a.id || '').localeCompare(String(b.id || '')));

function groupBy(rows, keyOf) {
  const groups = new Map();
  for (const row of rows) {
    const key = keyOf(row);
    const group = groups.get(key);
    if (group) group.push(row); else groups.set(key, [row]);
  }
  return groups;
}

export function researchBktUpdate(prior, correct, params) {
  const p = Math.min(1, Math.max(0, Number(prior)));
  const known = correct ? 1 - params.slip : params.slip;
  const unknown = correct ? params.guess : 1 - params.guess;
  const evidence = p * known + (1 - p) * unknown;
  const posterior = evidence ? p * known / evidence : p;
  return Math.min(1, Math.max(0, posterior + (1 - posterior) * params.learn));
}

export function researchBktPrediction(prior, params) {
  return prior * (1 - params.slip) + (1 - prior) * params.guess;
}

/**
 * Spread a «recent errors» signal from each node to its prerequisites.
 * The signal of a source is min(1, errors / 2) and decays by GRAPH_DECAY per edge;
 * a prerequisite keeps the strongest signal over all sources. Because the decay is
 * monotone, the strongest path is the shortest one, so a plain BFS per source is
 * exact (and linear instead of enumerating every path).
 */
function propagateToPrerequisites(requiresOf, errorCounts) {
  const activation = new Map();
  for (const [source, count] of errorCounts) {
    const start = Math.min(1, count / 2);
    const distance = new Map([[source, 0]]);
    const queue = [source];
    for (let head = 0; head < queue.length; head++) {
      const node = queue[head];
      const depth = distance.get(node);
      if (depth >= MAX_PROPAGATION_DEPTH) continue;
      for (const parent of requiresOf(node)) {
        if (distance.has(parent)) continue;
        distance.set(parent, depth + 1);
        queue.push(parent);
        const signal = start * GRAPH_DECAY ** (depth + 1);
        if (signal > (activation.get(parent) || 0)) activation.set(parent, signal);
      }
    }
  }
  return activation;
}

// ---------- mastery and spaced review ----------

/**
 * Product-level «mastered» label and its review schedule.
 *
 * Mastered requires (a) the BKT posterior ≥ 0.8 after ≥ 3 observations, (b) a
 * trailing run of ≥ 3 correct answers, and (c) at least 60 % accuracy once five or
 * more answers exist, so a long run of errors is not erased by a lucky streak.
 *
 * Reviews are spaced in real time: mastery starts a 3-day interval; only a correct
 * answer given when the review is due moves to the next interval (7, then 14 days).
 * Extra correct answers before the due date do not shorten or lengthen anything,
 * so five answers in one sitting no longer jump straight to a 14-day gap.
 */
export function masteryReviewStatus(attempts, topicId, mastery, nowMs) {
  const rows = chronological(attempts.filter(a => a.topic === topicId && isResearchAttempt(a)));
  return masteryReviewStatusFromRows(rows, mastery, nowMs);
}

const NOT_MASTERED = Object.freeze({mastered: false, due: true, dueAt: 0, intervalDays: 0});

function masteryReviewStatusFromRows(rows, mastery, nowMs) {
  if (Number(mastery?.n || 0) < MASTERY_STREAK || Number(mastery?.p || 0) < MASTERY_P) return {...NOT_MASTERED};
  const correctCount = rows.filter(row => row.correct === true).length;
  if (rows.length >= 5 && correctCount / rows.length < 0.6) return {...NOT_MASTERED};
  let runStart = rows.length;
  while (runStart > 0 && rows[runStart - 1].correct === true) runStart--;
  const run = rows.slice(runStart);
  if (run.length < MASTERY_STREAK) return {...NOT_MASTERED};
  let stage = 0;
  let dueAt = Number(run[MASTERY_STREAK - 1].timestamp || 0) + REVIEW_INTERVAL_DAYS[0] * DAY_MS;
  for (const row of run.slice(MASTERY_STREAK)) {
    const at = Number(row.timestamp || 0);
    if (at < dueAt) continue; // an early extra answer is not a review
    stage = Math.min(stage + 1, REVIEW_INTERVAL_DAYS.length - 1);
    dueAt = at + REVIEW_INTERVAL_DAYS[stage] * DAY_MS;
  }
  return {mastered: true, due: Number(nowMs) >= dueAt, dueAt, intervalDays: REVIEW_INTERVAL_DAYS[stage]};
}

/** Order: weakest active topics → reviews that are due → untouched → mastered not yet due. */
function orderByReview(rows, positionOf, untouched = []) {
  const byScore = (a, b) => b.score - a.score || positionOf(a.id) - positionOf(b.id);
  const byDue = (a, b) => a.review.dueAt - b.review.dueAt || positionOf(a.id) - positionOf(b.id);
  const active = rows.filter(row => !row.review.mastered).sort(byScore);
  const due = rows.filter(row => row.review.mastered && row.review.due).sort(byDue);
  const later = rows.filter(row => row.review.mastered && !row.review.due).sort(byDue);
  return [...active.map(row => row.id), ...due.map(row => row.id), ...untouched, ...later.map(row => row.id)];
}

// ---------- skill-level model (math skill graph) ----------

export function predictSkillQuestion(skillIds, states, params) {
  if (!skillIds?.length) throw new Error('Математичне завдання має містити щонайменше одну навичку');
  return skillIds.reduce((probability, id) => {
    const p = states.has(id) ? states.get(id) : params.p_init;
    return probability * researchBktPrediction(p, params);
  }, 1);
}

/** When a tagged misconception names one of the item's skills, only that skill is blamed. */
function blamedSkills(skillIds, correct, misconceptionId, misconceptions) {
  const targets = [...new Set(skillIds)];
  if (correct || !misconceptionId) return targets;
  const misconception = misconceptions.find(row => row.id === misconceptionId);
  const implicated = targets.filter(id => misconception?.related_skills?.includes(id)).sort();
  return implicated.length ? implicated.slice(0, 1) : targets;
}

export function updateSkillStates(skillIds, states, correct, misconceptionId, params, misconceptions = []) {
  const updated = new Map(states);
  for (const id of blamedSkills(skillIds, correct, misconceptionId, misconceptions)) {
    updated.set(id, researchBktUpdate(updated.has(id) ? updated.get(id) : params.p_init, correct, params));
  }
  return updated;
}

export function researchSkillGraphActivation(skills, attempts, nowMs, misconceptions = []) {
  const byId = new Map(skills.map(skill => [skill.id, skill]));
  const wrong = new Map();
  for (const attempt of attempts) {
    if (!isResearchAttempt(attempt) || attempt.correct !== false || !isRecent(attempt, nowMs)) continue;
    const misconceptionId = attempt.misconceptionId || attempt.misconception_id;
    for (const id of blamedSkills(attempt.skills || [], false, misconceptionId, misconceptions)) {
      if (byId.has(id)) wrong.set(id, (wrong.get(id) || 0) + 1);
    }
  }
  return propagateToPrerequisites(id => (byId.get(id)?.requires || []).filter(parent => byId.has(parent)), wrong);
}

export function recommendSkillGraph(skills, topics, attempts, params, nowMs, misconceptions = [], limit = 3) {
  const bySkill = new Map(skills.map(skill => [skill.id, skill]));
  const history = chronological(attempts.filter(a => isResearchAttempt(a) && String(a.topic || '').startsWith('math.')));
  const states = new Map();
  for (const attempt of history) {
    const ids = (attempt.skills || []).filter(id => bySkill.has(id));
    if (!ids.length) continue;
    const misconceptionId = attempt.misconceptionId || attempt.misconception_id;
    for (const id of blamedSkills(ids, Boolean(attempt.correct), misconceptionId, misconceptions)) {
      states.set(id, researchBktUpdate(states.has(id) ? states.get(id) : params.p_init, Boolean(attempt.correct), params));
    }
  }
  const activation = researchSkillGraphActivation(skills, history, nowMs, misconceptions);
  const order = new Map(topics.map((topic, index) => [topic.id, index]));
  const historyByTopic = groupBy(history, attempt => attempt.topic);
  const topicSkills = new Map();
  for (const skill of skills) if (order.has(skill.topic)) {
    const ids = topicSkills.get(skill.topic) || [];
    ids.push(skill.id);
    topicSkills.set(skill.topic, ids);
  }
  const stateOf = id => (states.has(id) ? states.get(id) : params.p_init);
  const rows = [...topicSkills].map(([id, ids]) => {
    const mean = ids.reduce((sum, skillId) => sum + stateOf(skillId), 0) / ids.length;
    const inherited = Math.max(0, ...ids.map(skillId => activation.get(skillId) || 0));
    const relevant = historyByTopic.get(id) || [];
    return {id, score: 0.75 * (1 - mean) + 0.25 * inherited,
      review: masteryReviewStatusFromRows(relevant, {p: mean, n: relevant.length}, nowMs)};
  });
  return orderByReview(rows, id => order.get(id)).slice(0, limit);
}

// ---------- topic-level variants ----------

export function researchGraphActivation(topics, attempts, nowMs) {
  const byId = new Map(topics.map(topic => [topic.id, topic]));
  const wrong = new Map();
  for (const attempt of attempts) {
    if (isResearchAttempt(attempt) && attempt.correct === false && isRecent(attempt, nowMs) && byId.has(attempt.topic)) {
      wrong.set(attempt.topic, (wrong.get(attempt.topic) || 0) + 1);
    }
  }
  return propagateToPrerequisites(id => (byId.get(id)?.requires || []).filter(parent => byId.has(parent)), wrong);
}

/** Prerequisites first; among topics that are ready, keep the authored order. */
function topologicalIds(topics) {
  const position = new Map(topics.map((topic, i) => [topic.id, i]));
  const done = new Set();
  const out = [];
  while (out.length < topics.length) {
    const pending = topics.filter(topic => !done.has(topic.id));
    const ready = pending.filter(topic => (topic.requires || []).every(id => done.has(id) || !position.has(id)));
    const next = (ready.length ? ready : pending).reduce((a, b) => (position.get(a.id) <= position.get(b.id) ? a : b));
    done.add(next.id);
    out.push(next.id);
  }
  return out;
}

const TOPIC_VARIANTS = Object.freeze(['fixed', 'frequency', 'bkt', 'bkt_graph', 'root_frontier']);

/** Return topic ids for fixed, frequency, BKT or graph-ranked BKT from prior attempts only. */
export function researchRecommendations(variant, topics, attempts, params, nowMs, limit = 3, skillCatalog = [], misconceptions = []) {
  if (variant === 'bkt_skill_graph') {
    if (!skillCatalog.length) throw new Error('bkt_skill_graph потребує skillCatalog');
    return recommendSkillGraph(skillCatalog, topics, attempts, params, nowMs, misconceptions, limit);
  }
  if (!TOPIC_VARIANTS.includes(variant)) throw new Error(`Невідомий варіант рекомендателя: ${variant}`);
  const ids = new Set(topics.map(t => t.id));
  const history = chronological(attempts.filter(a => isResearchAttempt(a) && ids.has(a.topic)));
  const byTopic = groupBy(history, attempt => attempt.topic);
  const topo = topologicalIds(topics);
  const topoPosition = new Map(topo.map((id, i) => [id, i]));

  if (variant === 'fixed') {
    // Follow the curriculum; skip a topic whose last two answers were both correct.
    const settled = id => {
      const last = (byTopic.get(id) || []).slice(-2);
      return last.length === 2 && last.every(a => Boolean(a.correct));
    };
    const eligible = topo.filter(id => !settled(id));
    return [...eligible, ...topo.filter(id => settled(id))].slice(0, limit);
  }

  const states = new Map();
  for (const [id, rows] of byTopic) {
    states.set(id, rows.reduce((p, a) => researchBktUpdate(p, Boolean(a.correct), params), params.p_init));
  }
  if (variant === 'root_frontier') {
    // Task 69 (MAN study, docs/research/root-frontier): rank a topic by the probability that it IS the root gap —
    // not yet known while its prerequisites are: (1 − p_T) · (Π p_parent)². Every topic takes part, so untried base
    // topics come first (as in the course order) until the learner's answers show where the real gap is.
    const byId = new Map(topics.map(topic => [topic.id, topic]));
    const pOf = id => (states.has(id) ? states.get(id) : params.p_init);
    const rows = topics.map(topic => {
      const parents = (topic.requires || []).filter(parent => byId.has(parent));
      const ready = parents.reduce((product, parent) => product * pOf(parent), 1);
      const topicRows = byTopic.get(topic.id) || [];
      return {id: topic.id, score: (1 - pOf(topic.id)) * ready ** 2,
        review: masteryReviewStatusFromRows(topicRows, {p: pOf(topic.id), n: topicRows.length}, nowMs)};
    });
    return orderByReview(rows, id => topoPosition.get(id)).slice(0, limit);
  }
  const activation = variant === 'bkt_graph' ? researchGraphActivation(topics, history, nowMs) : new Map();
  const ranked = new Set(byTopic.keys());
  for (const [id, signal] of activation) if (signal > 0) ranked.add(id);

  const scoreOf = id => {
    if (variant === 'frequency') {
      const recent = (byTopic.get(id) || []).filter(a => isRecent(a, nowMs));
      const correct = recent.filter(a => Boolean(a.correct)).length;
      return 1 - (correct + 1) / (recent.length + 2);
    }
    const weak = 1 - (states.has(id) ? states.get(id) : params.p_init);
    return variant === 'bkt' ? weak : 0.75 * weak + 0.25 * (activation.get(id) || 0);
  };
  const rows = [...ranked].map(id => {
    const topicRows = byTopic.get(id) || [];
    const p = states.has(id) ? states.get(id) : params.p_init;
    return {id, score: scoreOf(id), review: masteryReviewStatusFromRows(topicRows, {p, n: topicRows.length}, nowMs)};
  });
  return orderByReview(rows, id => topoPosition.get(id), topo.filter(id => !ranked.has(id))).slice(0, limit);
}

// ---------- home page cards ----------

const ANSWER_MARK = Object.freeze({true: '●', false: '○'});

/** Explain the research ranking in plain words; the ranking itself is not re-scored here. */
export function dashboardRecommendations(variant, topics, attempts, params, nowMs, limit = 3) {
  const ids = researchRecommendations(variant, topics, attempts, params, nowMs, limit);
  const byId = new Map(topics.map(topic => [topic.id, topic]));
  const research = attempts.filter(isResearchAttempt);
  const byTopic = groupBy(chronological(research), attempt => attempt.topic);
  const activation = variant === 'bkt_graph' ? researchGraphActivation(topics, research, nowMs) : new Map();
  const recentErrors = id => (byTopic.get(id) || []).filter(a => a.correct === false && isRecent(a, nowMs)).length;

  return ids.map(id => {
    const topic = byId.get(id);
    const history = byTopic.get(id) || [];
    const errors = recentErrors(id);
    const strongestChild = topics.filter(candidate => (candidate.requires || []).includes(id))
      .map(candidate => ({topic: candidate, count: recentErrors(candidate.id)}))
      .sort((a, b) => b.count - a.count)[0];
    let reason;
    if (!history.length && activation.get(id) > 0) {
      reason = 'ще не перевірена — коротка перевірка';
    } else if (strongestChild?.count) {
      reason = `можливо, базова тема для «${strongestChild.topic.title}» · ${countUk(strongestChild.count, FORMS.mistake)} за 30 днів`;
    } else if (history.length) {
      const latestFirst = [...history].reverse().slice(0, 5);
      const pattern = latestFirst.map(a => ANSWER_MARK[Boolean(a.correct)]).join(' ');
      const trailingCorrect = latestFirst.length >= 3 && latestFirst.slice(0, 3).every(a => a.correct);
      const p = history.reduce((value, a) => researchBktUpdate(value, Boolean(a.correct), params), params.p_init);
      const review = masteryReviewStatusFromRows(history, {p, n: history.length}, nowMs);
      if (review.mastered && !review.due) {
        reason = `засвоєно · наступне повторення через ${countUk(Math.max(1, Math.ceil((review.dueAt - nowMs) / DAY_MS)), FORMS.day)}`;
      } else if (review.mastered) {
        reason = `засвоєно · час повторити (інтервал ${review.intervalDays} дн.)`;
      } else if (trailingCorrect) {
        reason = `останні відповіді: ${pattern} · добре закріплюється`;
      } else if (errors) {
        reason = `останні відповіді: ${pattern} · варто перевірити`;
      } else {
        const last = Math.max(...history.map(a => Number(a.timestamp) || 0));
        reason = `${countUk(history.length, FORMS.attempt)} · остання ${new Date(last).toLocaleDateString('uk-UA')}`;
      }
    } else {
      reason = 'ще не було спроб — коротка перевірка покаже рівень';
    }
    return {...topic, observations: history.length, recentErrors: errors,
      activatingTopics: (topic.requires || []).filter(parentId => byId.has(parentId)), reason,
      confidence: {text: history.length ? countUk(history.length, FORMS.attempt) : 'ще немає спроб'}};
  });
}
