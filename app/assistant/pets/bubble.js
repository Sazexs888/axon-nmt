/**
 * Модуль M1 — Піксельна бульбашка діалогу (pets/bubble.js)
 * - Рамка піксельним box-shadow, шрифт інтерфейсу читабельний
 * - Вставка тексту виключно через textContent (ніякого innerHTML з даних)
 * - role="dialog", закриття Esc та кліком/тапом поза бульбашкою, фокус-пастка
 * - Поява: scale(0.9) -> 1 + opacity зі steps(3)
 */

const BUBBLE_STYLE_ID = 'vector-pets-bubble-styles';
let activeBubbleCleanup = null;

function ensureBubbleStyles() {
  if (typeof document === 'undefined' || document.getElementById(BUBBLE_STYLE_ID)) return;
  const style = document.createElement('style');
  style.id = BUBBLE_STYLE_ID;
  style.textContent = `
    .vpet-bubble {
      position: absolute;
      bottom: calc(100% + 12px);
      right: 0;
      min-width: 210px;
      max-width: 280px;
      background: var(--surface, #ffffff);
      color: var(--text, #0f172a);
      padding: 12px 14px;
      z-index: 60;
      font-family: system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif;
      font-size: 0.88rem;
      line-height: 1.4;
      box-shadow:
        0 -3px 0 0 var(--pet-outline, #0f172a),
        0 3px 0 0 var(--pet-outline, #0f172a),
        -3px 0 0 0 var(--pet-outline, #0f172a),
        3px 0 0 0 var(--pet-outline, #0f172a),
        0 6px 0 0 rgba(15, 23, 42, 0.18);
      transform-origin: bottom right;
      animation: vpet-bubble-in var(--dur-1, 160ms) steps(3, end) forwards;
      will-change: transform, opacity;
    }
    @keyframes vpet-bubble-in {
      0% { opacity: 0; transform: scale(0.9); }
      100% { opacity: 1; transform: scale(1); }
    }
    @media (prefers-reduced-motion: reduce) {
      .vpet-bubble { animation: none !important; }
    }
    body.reduce-motion .vpet-bubble {
      animation: none !important;
    }
    .vpet-bubble-text {
      margin: 0 0 10px;
      word-break: break-word;
    }
    .vpet-bubble-actions {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
      justify-content: flex-end;
    }
    .vpet-bubble-btn {
      cursor: pointer;
      font-family: inherit;
      font-size: 0.78rem;
      font-weight: 600;
      padding: 5px 10px;
      background: var(--accent-soft, #e0e7ff);
      color: var(--text, #0f172a);
      border: 2px solid var(--pet-outline, #0f172a);
      transition: transform var(--dur-1, 160ms) var(--ease-out, ease-out),
                  opacity var(--dur-1, 160ms) var(--ease-out, ease-out);
    }
    .vpet-bubble-btn:hover,
    .vpet-bubble-btn:focus-visible {
      transform: translateY(-1px);
      outline: 2px solid var(--accent, #6366f1);
      outline-offset: 1px;
    }
  `;
  document.head.appendChild(style);
}

/**
 * Показує піксельну діалогову бульбашку біля улюбленця.
 *
 * @param {HTMLElement} petEl - Контейнер або кнопка улюбленця
 * @param {{ text: string, actions?: Array<{label: string, onClick?: () => void}> }} options
 * @returns {{ close: () => void, element: HTMLElement }}
 */
export function showBubble(petEl, { text = '', actions = [] } = {}) {
  ensureBubbleStyles();
  if (activeBubbleCleanup) {
    activeBubbleCleanup();
  }

  const previousFocus = document.activeElement;
  const bubble = document.createElement('div');
  bubble.className = 'vpet-bubble';
  bubble.setAttribute('role', 'dialog');
  bubble.setAttribute('aria-modal', 'false');
  bubble.setAttribute('aria-label', 'Повідомлення помічника');

  const textP = document.createElement('p');
  textP.className = 'vpet-bubble-text';
  textP.textContent = String(text || '');
  bubble.appendChild(textP);

  const actionsBar = document.createElement('div');
  actionsBar.className = 'vpet-bubble-actions';

  const focusableButtons = [];
  const effectiveActions = Array.isArray(actions) && actions.length > 0
    ? actions
    : [{ label: 'Зрозуміло' }];

  effectiveActions.forEach(act => {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'vpet-bubble-btn';
    btn.textContent = String(act.label || 'ОК');
    btn.addEventListener('click', (e) => {
      e.stopPropagation();
      if (typeof act.onClick === 'function') act.onClick();
      close();
    });
    actionsBar.appendChild(btn);
    focusableButtons.push(btn);
  });

  bubble.appendChild(actionsBar);
  petEl.style.position = petEl.style.position || 'relative';
  petEl.appendChild(bubble);

  if (focusableButtons[0]) {
    focusableButtons[0].focus();
  }

  function onKeyDown(e) {
    if (e.key === 'Escape') {
      e.preventDefault();
      close();
      return;
    }
    if (e.key === 'Tab' && focusableButtons.length > 0) {
      const first = focusableButtons[0];
      const last = focusableButtons[focusableButtons.length - 1];
      if (e.shiftKey && document.activeElement === first) {
        e.preventDefault();
        last.focus();
      } else if (!e.shiftKey && document.activeElement === last) {
        e.preventDefault();
        first.focus();
      }
    }
  }

  function onOutsidePointer(e) {
    if (!bubble.contains(e.target)) {
      close();
    }
  }

  document.addEventListener('keydown', onKeyDown);
  setTimeout(() => {
    document.addEventListener('pointerdown', onOutsidePointer);
  }, 10);

  function close() {
    document.removeEventListener('keydown', onKeyDown);
    document.removeEventListener('pointerdown', onOutsidePointer);
    if (bubble.parentNode) bubble.remove();
    if (activeBubbleCleanup === close) activeBubbleCleanup = null;
    if (previousFocus && typeof previousFocus.focus === 'function') {
      try { previousFocus.focus(); } catch (_) {}
    }
  }

  activeBubbleCleanup = close;
  return { close, element: bubble };
}

export default showBubble;
