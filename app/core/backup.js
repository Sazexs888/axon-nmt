// Progress backup, pseudonymous participant ids and CSV export. Local-only.

export function validateBackup(value) {
  if (!value || value.format !== 'vektor-progress' || ![1, 2].includes(value.version) || !value.state || typeof value.state !== 'object') return {ok: false, reason: 'Файл не схожий на резервну копію Вектора.'};
  const state = value.state;
  if (!Array.isArray(state.attempts) || !Array.isArray(state.bookmarks) || !state.mastery || typeof state.mastery !== 'object') return {ok: false, reason: 'У копії бракує основних даних прогресу.'};
  if (state.planner !== undefined) {
    const planner = state.planner;
    if (!planner || typeof planner !== 'object' || Array.isArray(planner)) return {ok: false, reason: 'Налаштування планера в копії пошкоджені.'};
    if (planner.minutesPerDay !== undefined && (!Number.isInteger(planner.minutesPerDay) || planner.minutesPerDay < 5 || planner.minutesPerDay > 180)) return {ok: false, reason: 'Хвилини планера мають бути цілим числом від 5 до 180.'};
    if (planner.targetScore !== undefined && planner.targetScore !== null && (!Number.isInteger(planner.targetScore) || planner.targetScore < 100 || planner.targetScore > 200)) return {ok: false, reason: 'Особиста ціль має бути цілим числом від 100 до 200.'};
    if (planner.targetScores !== undefined && (!planner.targetScores || typeof planner.targetScores !== 'object' || Array.isArray(planner.targetScores) || Object.values(planner.targetScores).some(score => score !== null && (!Number.isInteger(score) || score < 100 || score > 200)))) return {ok: false, reason: 'Особисті цілі за предметами у копії пошкоджені.'};
    if (planner.examDate !== undefined && planner.examDate !== '' && !isValidIsoDate(planner.examDate)) return {ok: false, reason: 'Дата планера має бути коректною датою у форматі РРРР-ММ-ДД.'};
    if (planner.focusTopics !== undefined && (!Array.isArray(planner.focusTopics) || planner.focusTopics.length > 10 || planner.focusTopics.some(id => typeof id !== 'string' || id.length > 160))) return {ok: false, reason: 'Список тем планера пошкоджений.'};
  }
  if (state.profile !== undefined && (!state.profile || typeof state.profile !== 'object' || Array.isArray(state.profile) || (state.profile.name !== undefined && (typeof state.profile.name !== 'string' || state.profile.name.length > 40)))) return {ok: false, reason: 'Профіль у копії пошкоджений.'};
  if (state.selectedSubjects !== undefined && (!Array.isArray(state.selectedSubjects) || state.selectedSubjects.length > 4 || state.selectedSubjects.some(id => !['math', 'english', 'ukrainian', 'history'].includes(id)))) return {ok: false, reason: 'Список обраних предметів пошкоджений.'};
  if (state.recommendationEvents !== undefined && !Array.isArray(state.recommendationEvents)) return {ok: false, reason: 'Журнал рекомендацій у копії пошкоджений.'};
  if (Array.isArray(state.recommendationEvents) && state.recommendationEvents.length > 100000) return {ok: false, reason: 'У копії забагато подій рекомендацій.'};
  if (state.attempts.length > 100000 || state.bookmarks.length > 5000 || JSON.stringify(value).length > 50_000_000) return {ok: false, reason: 'Файл завеликий або має недопустиму кількість записів.'};
  // Every attempt must be a real answer record: a file with junk rows would otherwise
  // replace the learner's genuine history.
  const badAttempt = state.attempts.findIndex(attempt => !isValidAttempt(attempt));
  if (badAttempt >= 0) return {ok: false, reason: `Запис відповіді №${badAttempt + 1} у копії пошкоджений. Прогрес не змінено.`};
  if (state.bookmarks.some(id => typeof id !== 'string')) return {ok: false, reason: 'Список обраного в копії пошкоджений. Прогрес не змінено.'};
  return {ok: true, state};
}

function isValidAttempt(attempt) {
  return Boolean(attempt) && typeof attempt === 'object' && !Array.isArray(attempt)
    && typeof attempt.id === 'string' && attempt.id.length > 0 && attempt.id.length <= 120
    && typeof attempt.topic === 'string' && typeof attempt.question === 'string'
    && typeof attempt.correct === 'boolean'
    && Number.isFinite(Number(attempt.timestamp)) && Number(attempt.timestamp) > 0;
}

function isValidIsoDate(value) {
  if (typeof value !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;
  const date = new Date(`${value}T00:00:00Z`);
  return Number.isFinite(date.getTime()) && date.toISOString().slice(0, 10) === value;
}

export function parseBackupText(text) {
  let value;
  try { value = JSON.parse(String(text)); }
  catch { return {ok: false, reason: 'Файл пошкоджений або не є резервною копією AXON. Прогрес не змінено.'}; }
  return validateBackup(value);
}

export function makeBackup(state, exportedAt = new Date().toISOString()) {
  return {format: 'vektor-progress', version: 2, exportedAt, state};
}

export function makeParticipantId(cryptoApi = globalThis.crypto) {
  if (typeof cryptoApi?.randomUUID === 'function') return cryptoApi.randomUUID();
  const bytes = new Uint8Array(16);
  if (typeof cryptoApi?.getRandomValues === 'function') cryptoApi.getRandomValues(bytes);
  else for (let i = 0; i < bytes.length; i++) bytes[i] = Math.floor(Math.random() * 256);
  bytes[6] = (bytes[6] & 0x0f) | 0x40;
  bytes[8] = (bytes[8] & 0x3f) | 0x80;
  const hex = [...bytes].map(n => n.toString(16).padStart(2, '0')).join('');
  return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`;
}

export const ATTEMPT_CSV_COLUMNS = Object.freeze([
  'participant_id', 'subject_id', 'topic_id', 'question_id', 'skill_ids', 'response', 'correct',
  'score', 'max_score', 'seconds', 'timestamp_utc', 'mode', 'content_version', 'error_type_id', 'misconception_id',
]);

function csvField(value) {
  let text = value == null ? '' : typeof value === 'object' ? JSON.stringify(value) : String(value);
  return /[",\r\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text;
}

/** Create a local-only, pseudonymous CSV compatible with the evaluation script. */
export function attemptsToCsv(attempts, participantId = '') {
  const rows = [...(Array.isArray(attempts) ? attempts : [])]
    .sort((a, b) => Number(a.timestamp || 0) - Number(b.timestamp || 0))
    .map(a => [
      a.participantId || participantId, a.subject, a.topic, a.question, a.skills || [], a.response ?? a.chosenText,
      a.correct === true ? 1 : a.correct === false ? 0 : '', a.score, a.max, a.seconds,
      Number.isFinite(Number(a.timestamp)) ? new Date(Number(a.timestamp)).toISOString() : '',
      a.mode, a.contentVersion, a.errorTypeId, a.misconceptionId || '',
    ]);
  return [ATTEMPT_CSV_COLUMNS, ...rows].map(row => row.map(csvField).join(',')).join('\r\n') + '\r\n';
}

/** Change only the identifier used for future attempts; historical rows retain their pseudonym. */
export function withFutureParticipantCode(state, code) {
  return {...state, participantId: code};
}
