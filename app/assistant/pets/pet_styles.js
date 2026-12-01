// CSS of the pet controller (moved out of pet.js in task 66).
const PET_STYLE_ID = 'vector-pets-controller-styles';

export function ensurePetStyles() {
  if (typeof document === 'undefined' || document.getElementById(PET_STYLE_ID)) return;
  const style = document.createElement('style');
  style.id = PET_STYLE_ID;
  style.textContent = `
    .vpet-root {
      position: relative;
      display: inline-flex;
      align-items: center;
      gap: 6px;
      user-select: none;
      touch-action: none;
      will-change: transform;
    }
    .vpet-root.vpet-floating {
      position: absolute;
      left: 0;
      top: 0;
      z-index: 45;
      transition: transform var(--dur-3, 480ms) var(--spring, cubic-bezier(.2,.8,.2,1));
    }
    .vpet-root.vpet-dragging {
      transition: none !important;
      cursor: grabbing;
    }
    .vpet-btn {
      appearance: none;
      background: transparent;
      border: none;
      padding: 4px;
      cursor: grab;
      border-radius: var(--r-md, 14px);
      display: inline-flex;
      align-items: center;
      justify-content: center;
      transition: transform var(--dur-1, 160ms) var(--ease-out, ease-out),
                  opacity var(--dur-1, 160ms) var(--ease-out, ease-out);
    }
    .vpet-btn:focus-visible {
      outline: 2px solid var(--accent, #6366f1);
      outline-offset: 2px;
    }
    .vpet-collapse-btn {
      appearance: none;
      cursor: pointer;
      /* 40 px touch target (AGENTS.md §6) */
      width: 40px;
      height: 40px;
      border-radius: var(--r-sm, 8px);
      border: 1px solid var(--line, #cbd5e1);
      background: var(--surface, #ffffff);
      color: var(--text, #0f172a);
      font-size: 14px;
      line-height: 1;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      box-shadow: var(--shadow-1, none);
    }
    .vpet-collapsed .vpet-fx-stage {
      transform: scale(0.55);
      opacity: 0.72;
    }
    @media (prefers-reduced-motion: reduce) {
      .vpet-root.vpet-floating,
      .vpet-btn {
        transition: none !important;
      }
    }
    body.reduce-motion .vpet-root.vpet-floating,
    body.reduce-motion .vpet-btn {
      transition: none !important;
    }
  `;
  document.head.appendChild(style);
}
