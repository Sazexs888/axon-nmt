/** Offline-first upload queue for the research pilot (Supabase REST, no SDK). */
import {countUk, FORMS} from './core/plural.js';

const QUEUE_KEY = 'vektor-pilot-cloud-queue-v1';
const META_KEY = 'vektor-pilot-cloud-meta-v1';
export const CLOUD_TABLES = ['pilot_sessions', 'pilot_attempts', 'pilot_events', 'pilot_surveys'];
const BATCH = 50;

export function cloudConfigured(config) {
  return Boolean(config && /^https:\/\/[a-z0-9-]+\.supabase\.co\/?$/i.test(config.supabaseUrl || '') && String(config.anonKey || '').length > 20);
}

const RECORD_FORMS = Object.freeze(['запис', 'записи', 'записів']);

/**
 * Learner-facing sentence about uploads. Speaks in answers (what the learner counts on screen);
 * service rows (session start, recommendation events, survey) are mentioned only as «записи» in the queue.
 * Falls back to the total when meta predates per-table counting (syncedAttempts === null).
 */
export function describeCloudStatus(cloud) {
  if (!cloud?.enabled) return 'Дані зберігаються лише на цьому пристрої.';
  const answers = cloud.syncedAttempts ?? cloud.synced;
  const sent = `Надіслано в базу дослідження: ${countUk(answers, FORMS.answer)}`;
  if (cloud.pending) return `${sent}; чекають надсилання: ${countUk(cloud.pending, RECORD_FORMS)} (надішлються, щойно буде інтернет).`;
  return `${sent}, черга порожня.`;
}

export function createPilotCloud({config, storage = globalThis.localStorage, fetchImpl = globalThis.fetch?.bind(globalThis), now = () => Date.now()} = {}) {
  const enabled = cloudConfigured(config);
  const base = enabled ? config.supabaseUrl.replace(/\/$/, '') : '';
  const read = (key, fallback) => { try { return JSON.parse(storage?.getItem(key) || 'null') ?? fallback; } catch { return fallback; } };
  const write = (key, value) => { try { storage?.setItem(key, JSON.stringify(value)); } catch { /* storage full or disabled */ } };
  let flushing = null;
  const headers = () => ({apikey: config.anonKey, Authorization: `Bearer ${config.anonKey}`, 'Content-Type': 'application/json', Prefer: 'return=minimal'});

  function enqueue(table, row) {
    if (!enabled || !CLOUD_TABLES.includes(table) || !row?.id) return false;
    const queue = read(QUEUE_KEY, []);
    if (queue.some(item => item.table === table && item.row.id === row.id)) return false;
    queue.push({table, row}); write(QUEUE_KEY, queue);
    return true;
  }

  async function flushOnce() {
    let queue = read(QUEUE_KEY, []);
    let sent = 0;
    const sentByTable = {};
    // Count per table even when a later table fails: the rows already sent are stored server-side.
    const remember = () => {
      const meta = read(META_KEY, {});
      const byTable = {...(meta.syncedByTable || {})};
      for (const [table, n] of Object.entries(sentByTable)) byTable[table] = (byTable[table] || 0) + n;
      return {...meta, synced: (meta.synced || 0) + sent, syncedByTable: byTable};
    };
    for (const table of CLOUD_TABLES) {
      const rows = queue.filter(item => item.table === table).map(item => item.row);
      for (let i = 0; i < rows.length; i += BATCH) {
        const chunk = rows.slice(i, i + BATCH);
        let response = await fetchImpl(`${base}/rest/v1/${table}`, {method: 'POST', headers: headers(), body: JSON.stringify(chunk)});
        if (response.status === 409) {
          // A row from this batch already arrived earlier (its response was lost). Resend one by one;
          // a duplicate (409) then simply means «already stored».
          let failed = null;
          for (const row of chunk) {
            const single = await fetchImpl(`${base}/rest/v1/${table}`, {method: 'POST', headers: headers(), body: JSON.stringify([row])});
            if (!single.ok && single.status !== 409) { failed = single; break; }
          }
          response = failed || {ok: true, status: 201};
        }
        if (!response.ok) {
          write(META_KEY, {...remember(), lastError: `${response.status}`, lastErrorAt: now()});
          return {sent, pending: read(QUEUE_KEY, []).length, error: response.status};
        }
        const ids = new Set(chunk.map(row => row.id));
        queue = read(QUEUE_KEY, []).filter(item => !(item.table === table && ids.has(item.row.id)));
        write(QUEUE_KEY, queue); sent += chunk.length;
        sentByTable[table] = (sentByTable[table] || 0) + chunk.length;
      }
    }
    write(META_KEY, {...remember(), lastSyncAt: now(), lastError: null});
    return {sent, pending: queue.length, error: null};
  }

  async function flush() {
    if (!enabled || typeof fetchImpl !== 'function') return {sent: 0, pending: pendingCount(), error: enabled ? 'no-fetch' : 'disabled'};
    if (flushing) return flushing;
    flushing = flushOnce().catch(() => ({sent: 0, pending: pendingCount(), error: 'network'})).finally(() => { flushing = null; });
    return flushing;
  }

  /** Server-side check that the code was issued (RPC is security definer; reveals only true/false). */
  async function checkCode(code) {
    if (!enabled || typeof fetchImpl !== 'function') return null;
    try {
      const response = await fetchImpl(`${base}/rest/v1/rpc/pilot_code_ok`, {method: 'POST', headers: {...headers(), Prefer: 'return=representation'}, body: JSON.stringify({code})});
      if (!response.ok) return null;
      return (await response.json()) === true;
    } catch { return null; }
  }

  function pendingCount() { return read(QUEUE_KEY, []).length; }
  /**
   * synced counts every row (sessions, attempts, events, surveys); learners only think in answers,
   * so syncedAttempts / pendingAttempts are what the UI shows (live check 25.11.2026: «20 відповідей … (21)»).
   */
  function status() {
    const meta = read(META_KEY, {});
    const queue = read(QUEUE_KEY, []);
    return {enabled, pending: queue.length, pendingAttempts: queue.filter(item => item.table === 'pilot_attempts').length,
      synced: meta.synced || 0, syncedAttempts: meta.syncedByTable?.pilot_attempts ?? null,
      lastSyncAt: meta.lastSyncAt || null, lastError: meta.lastError || null};
  }

  return {enabled, enqueue, flush, checkCode, status};
}
