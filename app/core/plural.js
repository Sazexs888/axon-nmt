// Ukrainian plural forms. The only place that decides "1 спроба / 2 спроби / 5 спроб".

/** pluralUk(n, ['спроба', 'спроби', 'спроб']) → 1 спроба, 2 спроби, 5 спроб, 11 спроб, 21 спроба. */
export function pluralUk(n, [one, few, many]) {
  const value = Math.abs(Math.trunc(Number(n) || 0));
  const mod10 = value % 10;
  const mod100 = value % 100;
  if (mod10 === 1 && mod100 !== 11) return one;
  if (mod10 >= 2 && mod10 <= 4 && (mod100 < 12 || mod100 > 14)) return few;
  return many;
}

/** Number followed by the agreeing noun: countUk(5, FORMS.attempt) → «5 спроб». */
export const countUk = (n, forms) => `${n} ${pluralUk(n, forms)}`;

export const FORMS = Object.freeze({
  attempt: Object.freeze(['спроба', 'спроби', 'спроб']),
  mistake: Object.freeze(['помилка', 'помилки', 'помилок']),
  task: Object.freeze(['завдання', 'завдання', 'завдань']),
  answer: Object.freeze(['відповідь', 'відповіді', 'відповідей']),
  day: Object.freeze(['день', 'дні', 'днів']),
  word: Object.freeze(['слово', 'слова', 'слів']),
  card: Object.freeze(['картка', 'картки', 'карток']),
  minute: Object.freeze(['хвилина', 'хвилини', 'хвилин']),
});

export const attemptsWord = n => pluralUk(n, FORMS.attempt);
