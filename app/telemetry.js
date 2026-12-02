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

// Security audit MED-1: a random per-device write token; the server keeps only its SHA-256, so knowing a
// student_id is not enough to overwrite that student's row. Stored apart from the `vektor-*` backup keys.
const TOKEN_KEY = 'axon-telemetry-token';
export function telemetryToken(storage = globalThis.localStorage) {
  try {
    let token = storage?.getItem(TOKEN_KEY) || '';
    if (!/^[0-9a-f]{64}$/.test(token)) {
      const bytes = new Uint8Array(32);
      globalThis.crypto.getRandomValues(bytes);
      token = Array.from(bytes, b => b.toString(16).padStart(2, '0')).join('');
      storage?.setItem(TOKEN_KEY, token);
    }
    return token;
  } catch {
    return '';
  }
}

export async function pushTelemetrySnapshot(state, {fetchImpl = globalThis.fetch, storage = globalThis.localStorage} = {}) {
  const url = String(PILOT_CLOUD?.supabaseUrl || '').replace(/\/$/, '');
  const key = String(PILOT_CLOUD?.anonKey || '');
  if (!url || !key || typeof fetchImpl !== 'function') return {ok: false, reason: 'unconfigured'};
  const studentId = String(state?.participantId || '').trim();
  if (studentId.length < 4) return {ok: false, reason: 'no_student_id'};

  // Security audit MED-2: statistics leave the device only after the student joins a class by entering
  // its code (an explicit action); without a class nothing is sent. The code is limited to a short token.
  const classCode = String(state?.profile?.classCode || '').trim().slice(0, 12);
  if (!classCode) return {ok: false, reason: 'no_class'};
  const token = telemetryToken(storage);
  if (!token) return {ok: false, reason: 'no_token'};
  const summary = buildTelemetrySummary(state);
  const bodyObj = {
    p_student_id: studentId,
    p_class_code: classCode,
    p_summary: summary,
    p_token: token,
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
