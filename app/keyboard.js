const PRACTICE_INTERACTIVE = 'button,a,select,input,textarea,summary,[role="tab"],[contenteditable="true"]';

export function isPracticeHotkeyTargetInteractive(target) {
  return Boolean(target?.closest?.(PRACTICE_INTERACTIVE));
}

/**
 * Letter shortcuts by physical key (event.code): on the Ukrainian layout H types «р»
 * and B types «и», so `event.key === 'h'` never fired for most learners.
 * Returns 'hint', 'bookmark', an answer number 1–5, or null. Ctrl/Alt/Meta combos are ignored.
 */
export function practiceHotkey(event) {
  if (!event || event.ctrlKey || event.altKey || event.metaKey) return null;
  if (event.code === 'KeyH') return 'hint';
  if (event.code === 'KeyB') return 'bookmark';
  const code = String(event.code || '');
  const digit = /^(?:Digit|Numpad)([1-5])$/.exec(code)?.[1] || (/^[1-5]$/.test(String(event.key || '')) ? event.key : null);
  return digit ? Number(digit) : null;
}
