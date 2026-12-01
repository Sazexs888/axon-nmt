// Small, pure text helpers for the practice screen (counter and «next» button).
import {pluralUk} from './core/plural.js';

// These sessions add questions on the fly, so their current length is not their end.
const ADAPTIVE_MODES = new Set(['zeroRoute', 'weakOnly']);

/** «Завдання 3 з 22» for a set with a known end; open-ended practice shows only the number. */
export function questionCounterLabel({index, total, finite, mode = '', flashcard = false}) {
  const noun = flashcard ? 'Картка' : 'Завдання';
  const position = Math.max(0, Number(index) || 0) + 1;
  return finite && total > 0 && !ADAPTIVE_MODES.has(mode) ? `${noun} ${position} з ${total}` : `${noun} ${position}`;
}

/** Label of the button shown after an answer was checked or saved. */
export function nextAfterAnswerLabel({mode, finite, isLast}) {
  if (mode === 'exam') return isLast ? 'Завершити варіант →' : 'Наступне завдання →';
  if (mode === 'topicQuiz') return isLast ? 'Показати результат →' : 'Наступне завдання →';
  if (finite && isLast && !ADAPTIVE_MODES.has(mode)) return 'Завершити добірку →';
  return 'Наступне завдання →';
}

/** «22 завдання», «30 завдань» — the mock-exam note used a fixed «завдань». */
export function taskCountLabel(count) {
  const n = Math.max(0, Number(count) || 0);
  return `${n} ${pluralUk(n, ['завдання', 'завдання', 'завдань'])}`;
}

/**
 * Short feedback text: at most `limit` characters, never cut inside a $…$ formula
 * (a cut formula showed raw LaTeX such as «$\\dfrac{15}{20} - \\dfr»).
 */
export function shortExplanation(text, limit = 400) {
  const value = String(text ?? '');
  if (value.length <= limit) return value;
  let cut = value.slice(0, limit);
  if ((cut.match(/\$/g) || []).length % 2) cut = cut.slice(0, cut.lastIndexOf('$'));
  return `${cut.trimEnd()}…`;
}
