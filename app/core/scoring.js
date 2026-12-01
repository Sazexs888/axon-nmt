// Scoring and display of every supported НМТ response type.

const TYPE_ALIASES = Object.freeze({single: 'single_choice', multi3: 'multiple_choice', short: 'short_answer', sequence: 'ordering'});

/** Canonical response type of a question (authoring aliases from external packs included). */
export const questionType = question => TYPE_ALIASES[question?.type] || question?.type || 'single_choice';

/** Normalise a numeric short answer: spaces out, decimal comma → point, typographic minus → «-». */
export const normalizeNumericAnswer = value => String(value ?? '').trim().replace(/\s+/g, '').replace(/,/g, '.').replace(/[−–—]/g, '-');

/** Every accepted spelling of a short answer, without empty or missing keys. */
export function acceptedShortAnswers(question) {
  const raw = [question?.answer, question?.answer_value,
    ...(Array.isArray(question?.accepted_answers) ? question.accepted_answers : []),
    ...(Array.isArray(question?.accepted) ? question.accepted : [])];
  return [...new Set(raw.filter(value => value !== undefined && value !== null && String(value).trim() !== '').map(normalizeNumericAnswer))];
}

/** The key as it should be shown to the learner (first authored spelling). */
export function canonicalAnswer(question) {
  if (questionType(question) !== 'short_answer') return question?.answer;
  for (const value of [question?.answer, question?.answer_value, ...(question?.accepted_answers || []), ...(question?.accepted || [])]) {
    if (value !== undefined && value !== null && String(value).trim() !== '') return value;
  }
  return undefined;
}

const isChoiceIndex = (value, choices) => Number.isInteger(value) && value >= 0 && value < (choices?.length ?? Infinity);

const SCORERS = {
  single_choice(question, response) {
    // An unanswered item (null, '', undefined) must never match key 0.
    const chosen = typeof response === 'string' && /^\d+$/.test(response) ? Number(response) : response;
    return {score: isChoiceIndex(chosen, question.choices) && chosen === Number(question.answer) ? 1 : 0, max: 1};
  },
  multiple_choice(question, response) {
    const key = Array.isArray(question.answer) ? question.answer.map(Number) : [];
    const max = Number.isInteger(question.select) ? question.select : key.length;
    const raw = Array.isArray(response) ? response.map(Number) : [];
    const selected = new Set(raw);
    const valid = raw.length === selected.size && raw.length <= max && raw.every(index => isChoiceIndex(index, question.choices));
    return {score: valid ? Math.min(max, key.filter(index => selected.has(index)).length) : 0, max};
  },
  matching(question, response) {
    const key = question.answer && typeof question.answer === 'object' ? question.answer : {};
    const pairs = Object.entries(key);
    const score = pairs.filter(([left, right]) => response?.[left] !== undefined && response?.[left] !== null &&
      String(response[left]) === String(right)).length;
    return {score, max: pairs.length};
  },
  ordering(question, response) {
    const key = Array.isArray(question.answer) ? question.answer.map(Number) : [];
    const got = Array.isArray(response) ? response.map(Number) : [];
    // НМТ-2026, історія №25–27: 3 бали за повний порядок, 2 — правильні перша й остання, 1 — одна з них.
    const historyDefault = !question.scoring && (question.subjectId || question.subject) === 'history';
    const endpoints = (question.scoring === 'history_endpoints_2026' || historyDefault) && key.length >= 2;
    const max = Number.isInteger(question.max_score) ? question.max_score : endpoints ? Math.max(1, key.length - 1) : key.length;
    const validOrder = got.length === key.length && new Set(got).size === key.length && key.every(index => got.includes(index));
    if (!validOrder) return {score: 0, max};
    const exact = key.every((index, i) => got[i] === index);
    if (!endpoints) return {score: exact ? max : 0, max};
    const first = got[0] === key[0];
    const last = got.at(-1) === key.at(-1);
    return {score: exact ? max : first && last ? Math.max(1, max - 1) : first || last ? 1 : 0, max};
  },
  short_answer(question, response) {
    const max = Number.isFinite(question.max_score) ? question.max_score : 2;
    const value = normalizeNumericAnswer(response);
    if (value === '') return {score: 0, max};
    const numeric = Number(value);
    const hit = acceptedShortAnswers(question).some(answer => answer === value ||
      (Number.isFinite(numeric) && Number.isFinite(Number(answer)) && Math.abs(numeric - Number(answer)) <= 1e-9));
    return {score: hit ? max : 0, max};
  },
};
SCORERS.cloze_choice = SCORERS.single_choice;

/** Score the supported NMT-style response types using explicit per-item rules.
 * Ordering may declare `scoring: 'history_endpoints_2026'`; otherwise it is exact.
 */
export function scoreAnswer(question, response) {
  const type = questionType(question);
  const scorer = SCORERS[type];
  if (!scorer) throw new Error(`Непідтримуваний тип завдання: ${type}`);
  const {score, max} = scorer(question, response);
  return {score, max, correct: max > 0 && score === max};
}

/** Keep authored misconception tags as observations, not learner diagnoses. */
export function misconceptionForResponse(question, response) {
  const type = questionType(question);
  if (['single_choice', 'cloze_choice'].includes(type) && Number.isInteger(response)) {
    return question.choice_misconceptions?.[response] || '';
  }
  if (type === 'short_answer') {
    const normalized = normalizeNumericAnswer(response);
    const value = Number(normalized);
    if (normalized && Number.isFinite(value)) {
      const match = (question.known_wrong_values || []).find(row => {
        const expected = Number(String(row.value).replace(/[−–—]/g, '-'));
        return Number.isFinite(expected) && Math.abs(value - expected) <= 1e-9;
      });
      return match?.misconception_id || '';
    }
  }
  return '';
}

/** Never reconstruct a historical selected answer from a mutable option index. */
export function attemptAnswerLabel(attempt, question) {
  if (typeof attempt?.chosenText === 'string' && attempt.chosenText.length) return attempt.chosenText;
  if (!question || !Number.isInteger(attempt?.chosen)) return 'відповідь із попередньої версії завдання недоступна';
  return 'відповідь із попередньої версії завдання недоступна';
}

/** Human-readable correct/selected answer across all authored task types. */
/** The key as the learner should read it (short answers may keep it in answer_value). */
export function correctAnswerDisplay(question) { return responseDisplay(question, canonicalAnswer(question)); }

export function responseDisplay(question, response) {
  const type = questionType(question);
  if (type === 'single_choice' || type === 'cloze_choice') return Number.isInteger(response) ? question.choices?.[response] || 'не вибрано' : 'не вибрано';
  if (type === 'matching' && response && typeof response === 'object') return (question.left || []).map((left, i) => `${left} → ${question.right?.[response[i]] || 'не вибрано'}`).join('; ');
  if (type === 'ordering' && Array.isArray(response)) return response.map(i => question.items?.[i] || '').join(' → ');
  if (type === 'multiple_choice' && Array.isArray(response)) return response.map(i => question.choices?.[i] || '').join('; ') || 'не вибрано';
  return String(response ?? 'не вибрано');
}

/**
 * Plain-text explanation for any source schema: a string, or Gemini/VEKTOR
 * objects {answer, idea, steps[], ...}. Never returns "[object Object]".
 */
export function explanationText(question) {
  const e = question?.explanation;
  if (e == null) return '';
  if (typeof e === 'string') return e;
  if (typeof e !== 'object') return String(e);
  const steps = Array.isArray(e.steps) ? e.steps.filter(s => typeof s === 'string') : [];
  return [e.answer, e.idea, ...steps].filter(part => typeof part === 'string' && part.trim()).join(' ');
}

/**
 * The reason a chosen wrong option is wrong, if the item carries one: per-option notes from the
 * detailed explanation, notes for known wrong short answers, or ««X» — reason» rows. '' = no data,
 * so the caller falls back to a general hint instead of inventing a specific diagnosis.
 */
export function wrongChoiceReason(question, response) {
  if (!question || response == null) return '';
  const type = questionType(question);
  const details = question.detailed_explanation && typeof question.detailed_explanation === 'object' ? question.detailed_explanation : {};
  if (['single_choice', 'cloze_choice'].includes(type) && Number.isInteger(Number(response))) {
    const key = String(Number(response));
    for (const notes of [details.distractor_notes, details.wrong_options]) {
      const note = notes && !Array.isArray(notes) && typeof notes === 'object' ? notes[key] : null;
      if (typeof note === 'string' && note.trim()) return note.trim();
    }
  }
  if (type === 'short_answer') {
    const value = Number(normalizeNumericAnswer(response));
    const row = Number.isFinite(value) ? (question.known_wrong_values || []).find(item => Math.abs(Number(normalizeNumericAnswer(item.value)) - value) <= 1e-9) : null;
    if (row?.note_uk) return String(row.note_uk).trim();
  }
  const choice = Number.isInteger(Number(response)) && Array.isArray(question.choices) ? String(question.choices[Number(response)] ?? '') : String(response);
  const rows = Array.isArray(question.wrong_options) ? question.wrong_options : [];
  const match = choice ? rows.find(row => typeof row === 'string' && row.includes(`«${choice}»`)) : null;
  return match ? match.replace(/^.*?»\s*[—-]\s*/, '').trim() : '';
}
