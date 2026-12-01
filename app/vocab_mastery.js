// Mastery tracking for English 5000 vocabulary:
// - Words marked "Не знаю" or answered wrong enter the `unknown` list (streak = 0).
// - Answering a word in `unknown` correctly twice in a row (streak 1 -> 2) graduates it to `known`.
// - Answering an unseen word correctly marks it `known`.

export function canonicalVocabKey(id) {
  return String(id || '').replace(/^reverse:/, '');
}

export function normalizeVocabMastery(raw) {
  if (!raw || typeof raw !== 'object' || Array.isArray(raw)) return {};
  const out = {};
  for (const [key, row] of Object.entries(raw).slice(-6000)) {
    if (typeof key !== 'string' || !key || !row || typeof row !== 'object' || Array.isArray(row)) continue;
    const status = row.status === 'known' ? 'known' : row.status === 'unknown' ? 'unknown' : null;
    if (!status) continue;
    out[key] = {
      status,
      streak: Math.max(0, Math.min(10, Math.floor(Number(row.streak) || 0))),
      correctTotal: Math.max(0, Math.floor(Number(row.correctTotal) || 0)),
      wrongTotal: Math.max(0, Math.floor(Number(row.wrongTotal) || 0)),
      updatedAt: Math.max(0, Math.floor(Number(row.updatedAt) || 0)),
      ...(Number.isFinite(Number(row.dueAfter)) && Number(row.dueAfter) > 0 ? {dueAfter: Math.floor(Number(row.dueAfter))} : {}),
    };
  }
  return out;
}

export function recordVocabOutcome(vocabMastery, wordId, outcome, now = Date.now(), seenCount = 0) {
  const map = vocabMastery && typeof vocabMastery === 'object' ? vocabMastery : {};
  const key = canonicalVocabKey(wordId);
  if (!key) return {key: '', status: 'unknown', streak: 0, graduated: false};
  const prev = map[key] || {status: null, streak: 0, correctTotal: 0, wrongTotal: 0, updatedAt: 0};
  const previousStatus = prev.status || null;
  let next;
  let graduated = false;

  if (outcome === 'unknown') {
    const gap = 50 + Math.floor(Math.random() * 51);
    next = {
      status: 'unknown',
      streak: 0,
      correctTotal: prev.correctTotal || 0,
      wrongTotal: (prev.wrongTotal || 0) + 1,
      updatedAt: now,
      dueAfter: Math.max(0, Math.floor(Number(seenCount) || 0)) + gap,
    };
  } else {
    const correctTotal = (prev.correctTotal || 0) + 1;
    if (previousStatus === 'unknown') {
      const streak = (prev.streak || 0) + 1;
      if (streak >= 2) {
        graduated = true;
        next = {status: 'known', streak: 2, correctTotal, wrongTotal: prev.wrongTotal || 0, updatedAt: now};
      } else {
        const gap = 50 + Math.floor(Math.random() * 51);
        next = {
          status: 'unknown',
          streak,
          correctTotal,
          wrongTotal: prev.wrongTotal || 0,
          updatedAt: now,
          dueAfter: Math.max(0, Math.floor(Number(seenCount) || 0)) + gap,
        };
      }
    } else {
      next = {
        status: 'known',
        streak: Math.max(2, prev.streak || 2),
        correctTotal,
        wrongTotal: prev.wrongTotal || 0,
        updatedAt: now,
      };
    }
  }
  map[key] = next;
  return {key, ...next, previousStatus, graduated};
}

export function setVocabStatus(vocabMastery, wordId, status, now = Date.now()) {
  const map = vocabMastery && typeof vocabMastery === 'object' ? vocabMastery : {};
  const key = canonicalVocabKey(wordId);
  if (!key) return null;
  if (status !== 'known' && status !== 'unknown') {
    delete map[key];
    return null;
  }
  const prev = map[key] || {correctTotal: 0, wrongTotal: 0};
  map[key] = {
    status,
    streak: status === 'known' ? 2 : 0,
    correctTotal: prev.correctTotal || 0,
    wrongTotal: prev.wrongTotal || 0,
    updatedAt: now,
  };
  return map[key];
}

export function uniqueForwardVocabCards(cards) {
  const byWord = new Map();
  for (const card of cards || []) {
    if (!card || !card.vocabWord || card.reverse) continue;
    const key = canonicalVocabKey(card.familyId || card.id);
    if (!key) continue;
    const wordNorm = String(card.front || '').trim().toLowerCase();
    const dedupeKey = wordNorm || key;
    const existing = byWord.get(dedupeKey);
    // Prefer entries with CEFR vocabLevel over untagged duplicates.
    if (!existing || (!existing.vocabLevel && card.vocabLevel)) {
      byWord.set(dedupeKey, {...card, vocabKey: key});
    }
  }
  return [...byWord.values()];
}

export function summarizeVocabMastery(cards, vocabMastery) {
  const words = uniqueForwardVocabCards(cards);
  const map = vocabMastery && typeof vocabMastery === 'object' ? vocabMastery : {};
  let knownCount = 0;
  let unknownCount = 0;
  let unseenCount = 0;
  for (const word of words) {
    const st = map[word.vocabKey]?.status;
    if (st === 'known') knownCount++;
    else if (st === 'unknown') unknownCount++;
    else unseenCount++;
  }
  return {total: words.length, knownCount, unknownCount, unseenCount};
}

export function filterVocabWords(cards, vocabMastery, {list = 'all', level = 'all', topic = 'all', query = ''} = {}) {
  const words = uniqueForwardVocabCards(cards);
  const map = vocabMastery && typeof vocabMastery === 'object' ? vocabMastery : {};
  const q = String(query || '').trim().toLowerCase();
  return words.filter(word => {
    const entry = map[word.vocabKey];
    const st = entry?.status || 'unseen';
    if (list === 'known' && st !== 'known') return false;
    if (list === 'unknown' && st !== 'unknown') return false;
    if (list === 'unseen' && st !== 'unseen') return false;
    if (level === 'travel') {
      if (word.vocabTopic !== 'travel') return false;
    } else if (level !== 'all') {
      if (level === 'A2' ? !(word.vocabLevel === 'A1' || word.vocabLevel === 'A2') : word.vocabLevel !== level) return false;
    }
    if (topic !== 'all' && word.vocabTopic !== topic) return false;
    if (q) {
      const hay = `${word.front || ''} ${word.back || ''} ${word.example_sentence || ''}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });
}
