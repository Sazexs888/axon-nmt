// Loading primitives and the question registry used by content_loader.js (split out in task 66 so the
// loader stays under 400 lines). Behaviour is unchanged: the code was moved verbatim.
import {canonicalAnswer, questionType} from './core/scoring.js';

export async function fetchJson(url, label) {
  // prefetch.js may already be downloading this file: use it once, fall back to a normal fetch.
  const early = globalThis.__vektorPrefetch?.[url];
  if (early) {
    delete globalThis.__vektorPrefetch[url];
    try { return await early; } catch { /* retry below */ }
  }
  const response = await fetch(url, {cache: 'no-cache'});
  if (!response.ok) throw new Error(`${label}: HTTP ${response.status}`);
  return response.json();
}

export function warmOfflineCache(url) {
  try { navigator.serviceWorker?.controller?.postMessage({type: 'PRECACHE_ASSETS', assets: [String(url)]}); }
  catch { /* the offline cache is an optimisation only */ }
}

export function expectFormat(data, format, label, {version = null, list = 'questions'} = {}) {
  const ok = data?.format === format && (version === null || data.version === version) && (!list || Array.isArray(data[list]));
  if (!ok) throw new Error(`${label} має невідомий формат.`);
  return data;
}

export const RETRY_LATER = Symbol('retry-later');
/** Memoised loading of named resources with shared in-flight promises. */
export function createOnce() {
  const loaded = new Set();
  const pending = new Map();
  const once = (key, task) => {
    if (loaded.has(key)) return Promise.resolve(false);
    if (!pending.has(key)) {
      pending.set(key, (async () => {
        const changed = await task();
        // A failed fetch (offline, flaky network) must be retried later, not remembered as done.
        if (changed === RETRY_LATER) return false;
        loaded.add(key);
        return changed !== false;
      })().finally(() => pending.delete(key)));
    }
    return pending.get(key);
  };
  once.isLoaded = key => loaded.has(key);
  return once;
}

/** Owner of question ids and of the per-question data the learner model reads. */
export class QuestionRegistry {
  constructor(content) {
    this.content = content;
    this.ids = new Set();
    this.subjects = new Map(content.subjects.map(subject => [subject.id, subject]));
  }

  subject(id) {
    const subject = this.subjects.get(id);
    if (!subject) throw new Error(`У матеріалах немає предмета ${id}.`);
    return subject;
  }

  /** Authoring aliases and missing short-answer keys are fixed once, at the gate. */
  static normalize(question) {
    const type = questionType(question);
    if (type !== question.type && question.type !== undefined) question.type = type;
    if (type === 'multiple_choice' && question.select === undefined && Array.isArray(question.answer)) question.select = question.answer.length;
    if (type === 'short_answer' && (question.answer === undefined || question.answer === null || question.answer === '')) {
      const key = canonicalAnswer(question);
      if (key !== undefined) question.answer = key;
    }
    return question;
  }

  /**
   * Add one question. `onDuplicate: 'throw'` protects curated banks; external packs
   * that legitimately overlap use 'skip'.
   */
  add(subjectId, question, label, {onDuplicate = 'throw'} = {}) {
    if (!question?.id) throw new Error(`Завдання без ID у ${label}.`);
    // Reviewed-and-withdrawn items (hidden: true) never reach any learner-facing list.
    if (question.hidden === true) return false;
    if (this.ids.has(question.id)) {
      if (onDuplicate === 'skip') return false;
      throw new Error(`Повторний ID у ${label}: ${question.id}.`);
    }
    const subject = this.subject(subjectId);
    QuestionRegistry.normalize(question);
    this.ids.add(question.id);
    subject.questions.push(question);
    if (subjectId === 'math' && question.skills?.length) this.content.math_question_skills[question.id] = question.skills;
    return true;
  }

  addSource(source) {
    if (source?.id && !this.content.sources.some(row => row.id === source.id)) this.content.sources.push(source);
  }
}

/** External drafts must be marked as such; nothing unreviewed may pose as reviewed. */
export function assertExternalDraft(question, subjectId, label) {
  if (!question?.id || question.status !== 'draft' || question.reviewed_at !== null ||
      (subjectId && question.subject !== subjectId)) {
    throw new Error(`Некоректне завдання ${label}: ${question?.id || '(без ID)'}.`);
  }
}

/** Mock exams are keyed by subject and variant: reopening never duplicates or drops variants. */
export function mergeMockExams(current, incoming) {
  const byKey = new Map((current || []).map(row => [`${row.subject}:${row.variant}`, row]));
  for (const row of incoming || []) byKey.set(`${row.subject}:${row.variant}`, row);
  return [...byKey.values()];
}
