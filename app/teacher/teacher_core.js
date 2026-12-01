/**
 * Pure logic for the local teacher/researcher panel (CODEX_TASK_13, block F).
 * Works only on files the teacher drops into the page; nothing is sent anywhere.
 * No DOM access here: everything is testable in Node.
 */

export const PILOT_FORMAT = 'vektor-pilot';
const MAX_FILE_BYTES = 20 * 1024 * 1024;
const CODE_PATTERN = /^[A-Za-z0-9._-]{1,64}$/;

/** Parse one exported pilot file. Returns {ok:true, bundle} or {ok:false, error}. */
export function parsePilotFile(text, fileName = 'файл') {
  if (typeof text !== 'string' || !text.trim()) return {ok: false, error: `${fileName}: файл порожній.`};
  if (text.length > MAX_FILE_BYTES) return {ok: false, error: `${fileName}: файл завеликий (понад 20 МБ).`};
  let data;
  try { data = JSON.parse(text); } catch { return {ok: false, error: `${fileName}: це не JSON-файл.`}; }
  if (!data || data.format !== PILOT_FORMAT) return {ok: false, error: `${fileName}: це не експорт пілоту AXON.`};
  if (data.version !== 1) return {ok: false, error: `${fileName}: непідтримувана версія формату (${String(data.version)}).`};
  const participantId = String(data.participantId || '').trim();
  if (!CODE_PATTERN.test(participantId)) return {ok: false, error: `${fileName}: немає коректного коду учасника.`};
  const attempts = (Array.isArray(data.attempts) ? data.attempts : []).filter(row => row && typeof row === 'object').map(row => ({
    id: String(row.id ?? ''),
    participantId,
    subjectId: String(row.subject_id || ''),
    topicId: String(row.topic_id || ''),
    questionId: String(row.question_id || ''),
    skillIds: Array.isArray(row.skill_ids) ? row.skill_ids.map(String) : [],
    correct: row.correct === 1 ? 1 : row.correct === 0 ? 0 : null,
    seconds: Number.isFinite(Number(row.seconds)) ? Number(row.seconds) : null,
    timestamp: typeof row.timestamp_utc === 'string' ? row.timestamp_utc : null,
    mode: String(row.mode || ''),
    errorTypeId: String(row.error_type_id || ''),
    misconceptionId: String(row.misconception_id || ''),
  }));
  const events = (Array.isArray(data.recommendationEvents) ? data.recommendationEvents : []).filter(row => row && typeof row === 'object').map(row => ({
    id: String(row.id ?? ''),
    timestamp: Number(row.timestamp) || null,
    action: String(row.action || ''),
    shownTopicIds: Array.isArray(row.shownTopicIds) ? row.shownTopicIds.map(String) : [],
    topicId: row.topicId ? String(row.topicId) : '',
  }));
  return {ok: true, bundle: {participantId, exportedAt: String(data.exportedAt || ''), variant: String(data.variant || ''), attempts, events}};
}

/** Merge bundles: several exports of the same participant are combined, duplicate attempts dropped. */
export function mergeBundles(bundles) {
  const byParticipant = new Map();
  for (const bundle of bundles) {
    const entry = byParticipant.get(bundle.participantId) || {participantId: bundle.participantId, variant: bundle.variant, exportedAt: bundle.exportedAt, attempts: new Map(), events: new Map()};
    if (bundle.exportedAt > entry.exportedAt) entry.exportedAt = bundle.exportedAt;
    for (const attempt of bundle.attempts) {
      const key = attempt.id || `${attempt.questionId}|${attempt.timestamp}`;
      entry.attempts.set(key, attempt);
    }
    for (const event of bundle.events) entry.events.set(event.id || `${event.timestamp}|${event.action}`, event);
    byParticipant.set(bundle.participantId, entry);
  }
  return [...byParticipant.values()].sort((a, b) => a.participantId.localeCompare(b.participantId, 'uk'))
    .map(entry => ({...entry, attempts: [...entry.attempts.values()].sort(byTime), events: [...entry.events.values()].sort((a, b) => (a.timestamp || 0) - (b.timestamp || 0))}));
}

function byTime(a, b) { return String(a.timestamp || '').localeCompare(String(b.timestamp || '')); }

function rate(stats) { return stats.n ? stats.correct / stats.n : null; }

function tally(map, key, correct) {
  if (!key) return;
  const stats = map.get(key) || {n: 0, correct: 0};
  if (correct !== null) { stats.n += 1; stats.correct += correct; }
  map.set(key, stats);
}

/** Catalog of human titles: {topics: {id: title}, skills: {id: title}, errorTypes: {id: title}}. */
export function catalogFromContent(content, extras = {}) {
  const topics = {}; const skills = {}; const errorTypes = {}; const misconceptions = {};
  const cap = text => text ? text[0].toUpperCase() + text.slice(1) : text;
  // The research skill graph and the generator's misconception list carry the titles the seed lacks.
  for (const node of extras.skillGraph?.nodes || []) if (node?.id) skills[node.id] = cap(node.title_uk || node.title || '') || node.id;
  for (const row of extras.mathItems?.misconceptions || []) if (row?.id) misconceptions[row.id] = row.title_uk || row.title || row.id;
  for (const subject of content?.subjects || []) for (const topic of subject.topics || []) topics[topic.id] = topic.title || topic.id;
  for (const skill of content?.math_skills || []) skills[skill.id] = skill.title_uk || skill.title || skill.id;
  for (const row of content?.error_types || []) errorTypes[row.id] = row.title || row.label || row.id;
  return {topics, skills, errorTypes, misconceptions};
}

const titleOf = (dictionary, id) => (dictionary && dictionary[id]) || id;

/** Class overview used by the panel and the CSV export. */
export function classOverview(participants, catalog = {}) {
  const topicStats = new Map(); const skillStats = new Map(); const days = new Map();
  const misconceptions = new Map(); const errorTypes = new Map(); const recommended = new Map();
  const heat = {};
  let attemptCount = 0;
  for (const person of participants) {
    const personSkills = new Map();
    for (const attempt of person.attempts) {
      attemptCount += 1;
      tally(topicStats, attempt.topicId, attempt.correct);
      for (const skill of attempt.skillIds) { tally(skillStats, skill, attempt.correct); tally(personSkills, skill, attempt.correct); }
      const day = (attempt.timestamp || '').slice(0, 10);
      if (day) days.set(day, (days.get(day) || 0) + 1);
      if (attempt.correct === 0 && attempt.misconceptionId) misconceptions.set(attempt.misconceptionId, (misconceptions.get(attempt.misconceptionId) || 0) + 1);
      if (attempt.correct === 0 && attempt.errorTypeId) errorTypes.set(attempt.errorTypeId, (errorTypes.get(attempt.errorTypeId) || 0) + 1);
    }
    heat[person.participantId] = Object.fromEntries([...personSkills].map(([skill, stats]) => [skill, {n: stats.n, rate: rate(stats)}]));
    for (const event of person.events) if (event.action === 'shown') for (const topic of event.shownTopicIds) recommended.set(topic, (recommended.get(topic) || 0) + 1);
  }
  const top = (map, dictionary, limit = 5) => [...map].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0])).slice(0, limit).map(([id, count]) => ({id, title: titleOf(dictionary, id), count}));
  return {
    participantCount: participants.length,
    attemptCount,
    days: [...days].sort((a, b) => a[0].localeCompare(b[0])).map(([date, count]) => ({date, count})),
    topics: [...topicStats].map(([id, stats]) => ({id, title: titleOf(catalog.topics, id), n: stats.n, correct: stats.correct, rate: rate(stats)}))
      .sort((a, b) => (a.rate ?? 2) - (b.rate ?? 2) || b.n - a.n),
    skills: [...skillStats].map(([id, stats]) => ({id, title: titleOf(catalog.skills, id), n: stats.n, rate: rate(stats)}))
      .sort((a, b) => a.title.localeCompare(b.title, 'uk')),
    heat,
    topMisconceptions: top(misconceptions, catalog.misconceptions),
    topErrorTypes: top(errorTypes, catalog.errorTypes),
    topRecommended: top(recommended, catalog.topics),
  };
}

/** Details for one participant card. */
export function participantDetails(person, catalog = {}) {
  const skills = new Map(); const errors = new Map();
  for (const attempt of person.attempts) {
    for (const skill of attempt.skillIds) tally(skills, skill, attempt.correct);
    if (attempt.correct === 0) {
      // Same key as the class overview (error type), so one file gives one count on both screens.
      const key = attempt.errorTypeId || attempt.misconceptionId;
      if (key) errors.set(key, (errors.get(key) || 0) + 1);
    }
  }
  const answered = person.attempts.filter(row => row.correct !== null);
  return {
    participantId: person.participantId,
    attemptCount: person.attempts.length,
    rate: answered.length ? answered.reduce((sum, row) => sum + row.correct, 0) / answered.length : null,
    firstAt: person.attempts[0]?.timestamp || null,
    lastAt: person.attempts.at(-1)?.timestamp || null,
    skills: [...skills].map(([id, stats]) => ({id, title: titleOf(catalog.skills, id), n: stats.n, rate: rate(stats)}))
      .sort((a, b) => (a.rate ?? 2) - (b.rate ?? 2)),
    frequentErrors: [...errors].sort((a, b) => b[1] - a[1]).slice(0, 5).map(([id, count]) => ({id, title: titleOf(catalog.errorTypes, id) === id ? titleOf(catalog.misconceptions, id) : titleOf(catalog.errorTypes, id), count})),
    recentRecommendations: person.events.filter(event => event.action === 'shown').slice(-5).reverse()
      .map(event => ({timestamp: event.timestamp, topics: event.shownTopicIds.map(id => titleOf(catalog.topics, id))})),
  };
}

/** CSV cell: quoted, and neutralised against spreadsheet formula injection. */
export function csvCell(value) {
  let text = value === null || value === undefined ? '' : String(value);
  if (/^[=+\-@\t\r]/.test(text)) text = `'${text}`;
  return `"${text.replace(/"/g, '""')}"`;
}

/** Per-participant × skill summary as CSV (UTF-8 with BOM so Excel opens Cyrillic correctly). */
export function overviewCsv(participants, catalog = {}) {
  const header = ['participant_id', 'skill_id', 'skill_title', 'attempts', 'correct_share'];
  const lines = [header.map(csvCell).join(',')];
  for (const person of participants) {
    for (const skill of participantDetails(person, catalog).skills) {
      lines.push([person.participantId, skill.id, skill.title, skill.n, skill.rate === null ? '' : skill.rate.toFixed(2)].map(csvCell).join(','));
    }
  }
  return '﻿' + lines.join('\r\n') + '\r\n';
}

/** Five-step colour band for the heat map; null means «немає даних». */
export function heatLevel(cell, minAttempts = 2) {
  if (!cell || cell.rate === null || cell.n < minAttempts) return null;
  return Math.min(4, Math.floor(cell.rate * 5));
}
