// Error log queries over stored attempts.

/**
 * The learner may «clear» the error log: attempts stay stored, only entries made
 * strictly after the marker are shown. Without a marker everything is visible,
 * including legacy attempts that have no timestamp.
 */
export const isAfterClearMarker = (attempt, clearedAt = 0) => {
  const marker = Number(clearedAt) || 0;
  return marker <= 0 || (Number(attempt?.timestamp) || 0) > marker;
};

/** Describe past observed errors by topic and marked error type, never as a diagnosis. */
export function aggregateMistakes(attempts = [], now = Date.now(), clearedAt = 0) {
  const cutoff = now - 7 * 86400000;
  const groups = new Map();
  for (const attempt of Array.isArray(attempts) ? attempts : []) {
    if (!attempt || attempt.correct !== false || !isAfterClearMarker(attempt, clearedAt)) continue;
    const topic = String(attempt.topic || 'unknown');
    const errorType = String(attempt.errorTypeId || attempt.errorType || 'unknown');
    const key = `${topic}\u0000${errorType}`;
    const group = groups.get(key) || {topic, errorType, total: 0, last7Days: 0, recent: []};
    group.total++;
    if (Number(attempt.timestamp) >= cutoff && Number(attempt.timestamp) <= now) group.last7Days++;
    group.recent.push({question: attempt.question || null, timestamp: Number(attempt.timestamp) || null,
      chosenText: typeof attempt.chosenText === 'string' ? attempt.chosenText : null,
      response: attempt.response ?? null, chosen: attempt.chosen ?? null});
    groups.set(key, group);
  }
  return [...groups.values()].map(group => ({...group,
    recent: group.recent.sort((a, b) => (b.timestamp || 0) - (a.timestamp || 0)).slice(0, 3)}))
    .sort((a, b) => b.total - a.total || a.topic.localeCompare(b.topic));
}

/**
 * Wrong answers for the error log, newest first. Filters: subject, topic,
 * period ('all' | 'today' | '7d'), errorType (label from the question markup).
 * Entries made before `clearedAt` are hidden (the attempts themselves stay).
 */
export function filterErrorLog(attempts, {subject = '', topic = '', period = 'all', errorType = '', errorTypeId = '', clearedAt = 0} = {}, now = Date.now()) {
  const dayStart = new Date(now); dayStart.setHours(0, 0, 0, 0);
  const since = period === 'today' ? dayStart.getTime() : period === '7d' ? now - 7 * 86400000 : 0;
  return (Array.isArray(attempts) ? attempts : []).filter(a => a && !a.correct
    && isAfterClearMarker(a, clearedAt)
    && (a.timestamp || 0) >= since
    && (!subject || a.subject === subject)
    && (!topic || a.topic === topic)
    && (!errorTypeId || a.errorTypeId === errorTypeId)
    && (!errorType || a.errorType === errorType));
}

/** Latest unanswered-as-wrong question IDs, newest first, after the user's log-clear marker. */
export function latestWrongQuestionIds(attempts, clearedAt = 0) {
  const latest = new Map();
  [...(Array.isArray(attempts) ? attempts : [])]
    .filter(a => a && typeof a.question === 'string' && isAfterClearMarker(a, clearedAt))
    .sort((a, b) => Number(b.timestamp) - Number(a.timestamp))
    .forEach(a => { if (!latest.has(a.question)) latest.set(a.question, a); });
  return [...latest.values()].filter(a => !a.correct).map(a => a.question);
}
