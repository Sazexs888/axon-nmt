/* Full local attempt history. The app keeps only a recent window in localStorage. */
export const DB_NAME = 'vektor-attempt-history';
export const DB_VERSION = 2;
export const ATTEMPT_STORE = 'attempts';
export const RECOMMENDATION_STORE = 'recommendation_events';

export function openAttemptStore(factory = globalThis.indexedDB) {
  if (!factory || typeof factory.open !== 'function') {
    return Promise.reject(new Error('IndexedDB недоступна в цьому браузері.'));
  }
  return new Promise((resolve, reject) => {
    const request = factory.open(DB_NAME, DB_VERSION);
    request.onupgradeneeded = () => {
      const db = request.result;
      if (!db.objectStoreNames.contains(ATTEMPT_STORE)) {
        const store = db.createObjectStore(ATTEMPT_STORE, {keyPath: 'id'});
        store.createIndex('timestamp', 'timestamp', {unique: false});
        store.createIndex('participantId', 'participantId', {unique: false});
      }
      if (!db.objectStoreNames.contains(RECOMMENDATION_STORE)) {
        const events = db.createObjectStore(RECOMMENDATION_STORE, {keyPath: 'id'});
        events.createIndex('timestamp', 'timestamp', {unique: false});
        events.createIndex('participantId', 'participantId', {unique: false});
      }
    };
    request.onerror = () => reject(request.error || new Error('Не вдалося відкрити IndexedDB.'));
    request.onblocked = () => reject(new Error('Інше вікно блокує оновлення локального сховища.'));
    request.onsuccess = () => {
      const db = request.result;
      db.onversionchange = () => db.close();
      const run = (mode, operation) => new Promise((res, rej) => {
        const tx = db.transaction(ATTEMPT_STORE, mode);
        let value;
        try { value = operation(tx.objectStore(ATTEMPT_STORE)); }
        catch (error) { tx.abort(); rej(error); return; }
        tx.oncomplete = () => res(value?.result ?? value);
        tx.onerror = () => rej(tx.error || new Error('Помилка локального сховища.'));
        tx.onabort = () => rej(tx.error || new Error('Операцію локального сховища скасовано.'));
      });
      const runEvents = (mode, operation) => new Promise((res, rej) => {
        const tx = db.transaction(RECOMMENDATION_STORE, mode);
        let value;
        try { value = operation(tx.objectStore(RECOMMENDATION_STORE)); }
        catch (error) { tx.abort(); rej(error); return; }
        tx.oncomplete = () => res(value?.result ?? value);
        tx.onerror = () => rej(tx.error || new Error('Помилка локального журналу рекомендацій.'));
        tx.onabort = () => rej(tx.error || new Error('Операцію локального журналу скасовано.'));
      });
      resolve({
        getAll: () => run('readonly', store => store.getAll()),
        put: row => run('readwrite', store => store.put(row)),
        putMany: rows => run('readwrite', store => { for (const row of rows) store.put(row); }),
        replaceAll: rows => run('readwrite', store => {
          store.clear();
          for (const row of rows) store.put(row);
        }),
        clear: () => run('readwrite', store => store.clear()),
        getRecommendationEvents: () => runEvents('readonly', store => store.getAll()),
        putRecommendationEvent: row => runEvents('readwrite', store => store.put(row)),
        clearRecommendationEvents: () => runEvents('readwrite', store => store.clear()),
        close: () => db.close(),
      });
    };
  });
}

/** Load the complete journal or return a bounded localStorage fallback without throwing. */
export async function initializeAttemptHistory({
  factory = globalThis.indexedDB,
  localAttempts = [],
  participantId,
  fallbackLimit = 200,
  pendingAttempts = () => [],
  openStore = () => openAttemptStore(factory),
  openTimeoutMs = 3000,
} = {}) {
  let store = null;
  try {
    let timedOut = false, timer;
    const opening = Promise.resolve().then(openStore);
    opening.then(lateStore => { if (timedOut) lateStore?.close?.(); }).catch(() => {});
    try {
      store = await Promise.race([opening, new Promise((_, reject) => {
        timer = setTimeout(() => { timedOut = true; reject(new Error('IndexedDB не відповіла за 3 секунди. Працюємо з обмеженим локальним сховищем.')); }, Math.max(0, openTimeoutMs));
      })]);
    } finally { clearTimeout(timer); }
    await store.putMany(localAttempts.map(row => ({...row, participantId: row.participantId || participantId})));
    // Rows created after the snapshot are queued. Drain both before and during
    // readback; returning immediately after the final empty check lets the app
    // mark storage ready without an event-loop gap.
    let all;
    while (true) {
      const pending = pendingAttempts();
      if (pending.length) await store.putMany(pending.map(row => ({...row, participantId: row.participantId || participantId})));
      all = await store.getAll();
      const arrivedDuringRead = pendingAttempts();
      if (!arrivedDuringRead.length) break;
      await store.putMany(arrivedDuringRead.map(row => ({...row, participantId: row.participantId || participantId})));
    }
    const attempts = all.map(row => row.participantId ? row : {...row, participantId})
      .sort((a, b) => Number(b.timestamp || 0) - Number(a.timestamp || 0));
    const missingIds = all.filter(row => !row.participantId);
    if (missingIds.length) await store.putMany(missingIds.map(row => ({...row, participantId})));
    return {store, attempts, mode: 'indexeddb', warning: ''};
  } catch (error) {
    store?.close();
    const allLocal = [...localAttempts, ...pendingAttempts()];
    const unique = [...new Map(allLocal.map(row => [row.id || `${row.timestamp}:${row.question}`, row])).values()];
    return {
      store: null,
      attempts: unique.sort((a, b) => Number(b.timestamp || 0) - Number(a.timestamp || 0)).slice(0, fallbackLimit).map(row => ({...row, participantId: row.participantId || participantId})),
      mode: 'limited',
      warning: error instanceof Error ? error.message : String(error),
    };
  }
}
