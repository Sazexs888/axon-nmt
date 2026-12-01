import {PILOT_CLOUD} from './pilot_config.js';
import {estimateNmt200} from './nmt_score.js';

const SUBJECT_IDS = ['math', 'ukrainian', 'history', 'english'];

export function buildTelemetrySummary(state) {
  const attempts = Array.isArray(state?.attempts) ? state.attempts : [];
  let attemptsTotal = 0;
  let correctTotal = 0;
  const subjects = Object.fromEntries(SUBJECT_IDS.map(id => [id, {attempts: 0, correct: 0}]));

  for (const row of attempts) {
    if (!row || typeof row !== 'object') continue;
    attemptsTotal++;
    const ok = Boolean(row.correct);
    if (ok) correctTotal++;
    const sid = row.subjectId || row.subject;
    if (subjects[sid]) {
      subjects[sid].attempts++;
      if (ok) subjects[sid].correct++;
    }
  }

  const vocabMastery = state?.vocabMastery && typeof state.vocabMastery === 'object' ? state.vocabMastery : {};
  let vocabKnown = 0;
  let vocabUnknown = 0;
  for (const entry of Object.values(vocabMastery)) {
    if (entry?.status === 'known') vocabKnown++;
    else if (entry?.status === 'unknown') vocabUnknown++;
  }

  const exams = Array.isArray(state?.examHistory) ? state.examHistory : [];
  const lastRaw = exams.length ? exams[exams.length - 1] : null;
  let lastExam = null;
  if (lastRaw && typeof lastRaw === 'object') {
    const raw = Number(lastRaw.score ?? lastRaw.correct) || 0;
    const total = Number(lastRaw.maxScore ?? lastRaw.total) || 0;
    const est = estimateNmt200(lastRaw.subjectId, raw, total);
    lastExam = {
      subjectId: String(lastRaw.subjectId || ''),
      raw,
      total,
      score200: est?.passed ? est.score200 : null,
      passed: est ? est.passed : null,
    };
  }

  return {
    attemptsTotal,
    correctTotal,
    accuracyPct: attemptsTotal ? Math.round((correctTotal / attemptsTotal) * 100) : 0,
    minutes: Math.round(Number(state?.minutes) || 0),
    streak: Math.round(Number(state?.streak) || 0),
    subjects,
    vocab: {known: vocabKnown, unknown: vocabUnknown},
    lastExam,
  };
}

let syncTimer = null;
let lastPayloadHash = '';

export async function pushTelemetrySnapshot(state, {fetchImpl = globalThis.fetch} = {}) {
  const url = String(PILOT_CLOUD?.supabaseUrl || '').replace(/\/$/, '');
  const key = String(PILOT_CLOUD?.anonKey || '');
  if (!url || !key || typeof fetchImpl !== 'function') return {ok: false, reason: 'unconfigured'};
  const studentId = String(state?.participantId || '').trim();
  if (studentId.length < 4) return {ok: false, reason: 'no_student_id'};

  const classCode = String(state?.profile?.classCode || 'open').trim() || 'open';
  const displayName = String(state?.profile?.name || '').trim().slice(0, 40);
  const summary = buildTelemetrySummary(state);
  const bodyObj = {
    p_student_id: studentId,
    p_class_code: classCode,
    p_display_name: displayName,
    p_summary: summary,
  };
  const hash = JSON.stringify(bodyObj);
  if (hash === lastPayloadHash) return {ok: true, skipped: true};

  try {
    const res = await fetchImpl(`${url}/rest/v1/rpc/upsert_student_telemetry`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        apikey: key,
        Authorization: `Bearer ${key}`,
      },
      body: hash,
    });
    if (!res.ok) return {ok: false, status: res.status};
    lastPayloadHash = hash;
    return {ok: true};
  } catch {
    return {ok: false, reason: 'network'};
  }
}

export function scheduleTelemetrySync(state, delayMs = 8000) {
  if (!state || typeof navigator !== 'undefined' && navigator.onLine === false) return;
  if (syncTimer) clearTimeout(syncTimer);
  syncTimer = setTimeout(() => {
    syncTimer = null;
    void pushTelemetrySnapshot(state);
  }, delayMs);
}
