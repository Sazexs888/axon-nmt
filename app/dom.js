// Невеликі DOM-утиліти, спільні для екранів застосунку.
export const $ = (selector, root = document) => root.querySelector(selector);
export const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
export const percent = value => Math.round(value * 100);
/** A BKT estimate is a probability, never certainty: show it within 1–99 % (7/10 correct must not read as «100 %»). */
export const masteryPercent = value => Math.min(99, Math.max(1, Math.round(Number(value) * 100) || 1));
export function escapeHTML(value) {
  return String(value).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
}
// Use for values interpolated into quoted HTML attributes. It intentionally
// shares the HTML text escaping rules because quoted attributes need the same
// five characters escaped.
export const escapeAttr = escapeHTML;
export function resultRing(earned, maximum, label = 'Результат') {
  // Numbers are interpolated into markup below; coerce so a malformed caller can never inject text (task 66).
  earned = Number(earned) || 0; maximum = Number(maximum) || 0;
  const ratio = maximum > 0 ? Math.max(0, Math.min(1, earned / maximum)) : 0;
  const pct = Math.round(ratio * 100);
  return `<div class="result-ring-row"><span class="result-ring" role="img" aria-label="${escapeHTML(label)}: ${pct}%" style="--result-pct:${pct}%"><b>${pct}%</b></span><span><b>${escapeHTML(label)}</b><small>${earned} із ${maximum} балів</small></span></div>`;
}
export function emptyStateMarkup(title, description, actionLabel, page = 'subjects') {
  return `<section class="empty-state"><svg class="empty-state-art" viewBox="0 0 96 72" aria-hidden="true"><path d="M16 15.5c10-4 20-3 32 3v38c-12-6-22-7-32-3zM80 15.5c-10-4-20-3-32 3v38c12-6 22-7 32-3z"/><path d="M25 27c6-1 11 0 16 3M25 35c6-1 11 0 16 3M71 27c-6-1-11 0-16 3M71 35c-6-1-11 0-16 3"/><circle cx="48" cy="12" r="3"/></svg><h3>${escapeHTML(title)}</h3><p>${escapeHTML(description)}</p><button class="subtle-button" data-page="${escapeHTML(page)}">${escapeHTML(actionLabel)} <span aria-hidden="true">→</span></button></section>`;
}
let toastTimer;
export function showToast(message) {
  const element = $('#toast');
  if (!element) return;
  element.textContent = message;
  element.classList.add('visible');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => element.classList.remove('visible'), 2600);
}
