// Prerequisite hypotheses: a wrong answer opens a check, two different probes decide.
// The wording is deliberately cautious: the app never issues a diagnosis.
import {questionsFor} from './purposes.js';

/**
 * After a wrong answer in `failedTopicId`, look for a diagnostic question in a
 * DIRECT prerequisite (topic.requires), using only questions marked `diagnostic`.
 * Never invents a task.
 * Returns {kind: 'none'} when the topic has no prerequisites,
 * {kind: 'insufficient', prerequisites} when no (further) diagnostic question exists,
 * {kind: 'diagnostic', prerequisite, question} otherwise. Among the questions of a
 * prerequisite the one answered least recently (never answered first) is chosen.
 * With a `hypothesis`, only ITS prerequisite is searched and questions already used
 * as evidence are skipped: probe 2 is never a repeat and never a different topic.
 */
export function planDiagnostic(failedTopicId, topics, questions, attempts = [], hypothesis = null) {
  const byId = Object.fromEntries(topics.map(t => [t.id, t]));
  const prerequisites = (byId[failedTopicId]?.requires || []).filter(id => id in byId && id !== failedTopicId && (!hypothesis || id === hypothesis.prerequisite));
  if (!prerequisites.length) return {kind: 'none'};
  const evidenceIds = new Set((hypothesis?.evidence || []).map(e => e.question));
  const lastSeen = {};
  for (const a of attempts) if (a.question && !(a.question in lastSeen)) lastSeen[a.question] = a.timestamp || 0;
  for (const id of prerequisites) {
    const pool = questionsFor('diagnostic', questions).filter(q => q.topic === id && !evidenceIds.has(q.id));
    if (!pool.length) continue;
    const question = [...pool].sort((a, b) => (lastSeen[a.id] ?? -1) - (lastSeen[b.id] ?? -1))[0];
    return {kind: 'diagnostic', prerequisite: byId[id], question};
  }
  return {kind: 'insufficient', prerequisites: prerequisites.map(id => byId[id])};
}

export function openHypothesis(hypotheses, {topic, prerequisite, question, triggerAttempt}, now = Date.now()) {
  const existing = hypotheses.find(h => h.status === 'open' && h.topic === topic && h.prerequisite === prerequisite);
  if (existing) return {hypothesis: existing, created: false};
  return {hypothesis: {id: `h${now.toString(36)}${Math.random().toString(36).slice(2, 6)}`, topic, prerequisite, question, triggerAttempt, status: 'open', evidence: [], created: now}, created: true};
}

/** Count only distinct prerequisite probes; the initiating mistake is contextual, not probe evidence. */
export function resolveHypothesis(hypothesis, {question, correct, attemptId}, now = Date.now()) {
  if (hypothesis.status !== 'open') return hypothesis; // a concluded check never changes again
  const previous = Array.isArray(hypothesis.evidence) ? hypothesis.evidence : [];
  if (previous.some(e => e.question === question)) return hypothesis;
  const evidence = [...previous, {question, correct: Boolean(correct), attemptId, timestamp: now}];
  if (evidence.length < 2) return {...hypothesis, evidence, question, status: 'open'};
  const status = evidence.every(e => e.correct) ? 'not_supported' : evidence.every(e => !e.correct) ? 'supported' : 'inconclusive';
  return {...hypothesis, evidence, status, resolved: now};
}

export const HYPOTHESIS_TEXT = Object.freeze({
  open: 'перевірка триває: висновку ще немає',
  legacy: 'стара перевірка з однією відповіддю: висновку немає (тепер потрібні дві різні перевірки)',
  not_supported: 'дві перевірки не виявили сигналу про пробіл; це не доказ повного засвоєння',
  supported: 'дві перевірки дали повторний сигнал про можливий пробіл; це не формальний діагноз',
  inconclusive: 'відповіді суперечать одна одній: даних недостатньо, система утримується від висновку',
  insufficient: 'не вдалося зібрати дві різні перевірки: система утримується від висновку',
});

/** Status text that matches the actual number of probes (0, 1 or 2 of 2). */
export function hypothesisText(h) {
  const n = Array.isArray(h?.evidence) ? h.evidence.length : 0;
  if (h?.status === 'open') return n ? 'перевірка триває: є 1 відповідь із 2, висновку ще немає' : 'перевірку ще не почато: потрібні 2 різні відповіді';
  if (h?.legacy) return HYPOTHESIS_TEXT.legacy;
  return HYPOTHESIS_TEXT[h?.status] || 'стан перевірки невідомий';
}

const HYPOTHESIS_STATUSES = new Set(['open', 'not_supported', 'supported', 'inconclusive', 'insufficient']);
/**
 * Repair stored hypotheses (old versions, damaged localStorage). Stage-2 records were
 * concluded after ONE probe and have no `evidence`; they become `insufficient` + `legacy`
 * instead of claiming a two-probe result. Entries without topic/prerequisite are dropped.
 */
export function normalizeHypotheses(raw, attempts = []) {
  if (!Array.isArray(raw)) return [];
  const attemptById = Object.fromEntries((Array.isArray(attempts) ? attempts : []).filter(a => a && a.id).map(a => [a.id, a]));
  return raw.filter(h => h && typeof h === 'object' && typeof h.topic === 'string' && typeof h.prerequisite === 'string' && typeof h.id === 'string').map(h => {
    if (Array.isArray(h.evidence)) {
      const evidence = h.evidence.filter(e => e && typeof e.question === 'string').map(e => ({...e, correct: Boolean(e.correct)}))
        .filter((e, i, list) => list.findIndex(x => x.question === e.question) === i).slice(0, 2);
      let status = HYPOTHESIS_STATUSES.has(h.status) ? h.status : 'insufficient';
      if (status === 'open' && evidence.length >= 2) status = evidence.every(e => e.correct) ? 'not_supported' : evidence.every(e => !e.correct) ? 'supported' : 'inconclusive';
      if (['not_supported', 'supported', 'inconclusive'].includes(status) && evidence.length < 2) status = 'insufficient';
      return {...h, evidence, status};
    }
    // legacy record without evidence
    const probe = h.diagnosticAttempt && attemptById[h.diagnosticAttempt];
    const evidence = probe ? [{question: probe.question, correct: Boolean(probe.correct), attemptId: probe.id, timestamp: probe.timestamp || 0}] : [];
    if (h.status === 'open') return {...h, evidence, status: 'open'};
    return {...h, evidence, status: 'insufficient', legacy: true};
  });
}
