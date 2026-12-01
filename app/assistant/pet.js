import { createPet, loadPetData } from './pets/pet.js';
import { renderMathIn } from '../math_render.js';
import { requestAiExplanation } from './ai.js';

const pet = document.querySelector('[data-pet-widget]');
// Стилі вихованця — у styles.css (завантажуються до появи віджета, без мерехтіння).
if (pet) {
  const host = pet.querySelector('[data-gemini-pet-host]');
  const labels = { calm: 'Чим допомогти?', thinking: 'Чим допомогти?', happy: 'Чудово! Рухаємося далі', encourage: 'Помилка — це крок до розуміння' };
  let state = 'calm';
  // The menu is closed until the learner taps the pet: it must never cover a task.
  let collapsed = true;
  let exam = false;
  let disabled = false;
  let enabled = true;
  let helped = false;
  let currentQuestion = null;
  let selectedAnswer = null;
  let attempted = false;
  let stepIndex = 0;
  let currentPage = (location.hash.match(/^#\/([\w-]+)/) || [])[1] || 'today';
  const onHelpPage = () => currentPage === 'practice' || currentPage === 'lesson';
  let rememberPosition = true;
  const POSITION_KEY = 'vector_pet_positions_v2';
  const viewport = () => ({width: document.documentElement.clientWidth || innerWidth, height: document.documentElement.clientHeight || innerHeight});
  const readPositions = () => { try { const value = JSON.parse(localStorage.getItem(POSITION_KEY) || '{}'); return value && typeof value === 'object' ? value : {}; } catch { return {}; } };
  const saveOuterPosition = () => {
    if (!rememberPosition) return;
    const rect = pet.getBoundingClientRect();
    const view = viewport();
    const x = Math.max(0, Math.min(1, rect.left / Math.max(1, view.width - rect.width)));
    const y = Math.max(0, Math.min(1, rect.top / Math.max(1, view.height - rect.height)));
    try { const all = readPositions(); all[currentPage] = {x, y}; localStorage.setItem(POSITION_KEY, JSON.stringify(all)); } catch { /* private mode */ }
  };
  const restoreOuterPosition = () => {
    if (!rememberPosition) return;
    const saved = readPositions()[currentPage];
    if (!saved || !Number.isFinite(saved.x) || !Number.isFinite(saved.y)) return;
    requestAnimationFrame(() => {
      const rect = pet.getBoundingClientRect();
      const view = viewport();
      setOuterPosition(saved.x * Math.max(0, view.width - rect.width), saved.y * Math.max(0, view.height - rect.height));
    });
  };
  // Menu wording: say what each action does.
  const relabel = (selector, text) => { const el = pet.querySelector(selector); if (el) el.textContent = text; };
  relabel('[data-pet-help]', 'Розбір крок за кроком');
  relabel('[data-pet-ai]', 'Пояснення ШІ');
  relabel('[data-pet-disable]', 'Сховати помічника');
  let character = pet.dataset.petCharacter || 'atomik';
  const mapId = id => ({ atom: 'atomik', cat: 'atomik', fox: 'sigma', owl: 'sonechko', dragon: 'kometa', capybara: 'teabit' }[id] || id);
  // Saved settings are read directly: the settings event from app.js fires before the pet is ready.
  const saved = (() => { try { return JSON.parse(localStorage.getItem('vektor-prototype-state-v2') || '{}')?.profile || {}; } catch { return {}; } })();
  enabled = saved.petEnabled !== false;
  rememberPosition = saved.petRememberPosition !== false;
  let userScale = Math.max(2, Math.min(4, Number(saved.petScale) || 3));
  let renderMode = saved.petStyle === 'pixel' ? 'pixel' : 'hd';
  if (!pet.dataset.petCharacter && saved.petCharacter) character = saved.petCharacter;
  // On phones the pet is drawn one step smaller so the sprite fits its 60–72 px host.
  const fitScale = () => (viewport().width <= 900 ? Math.min(userScale, 2) : userScale);
  await loadPetData(mapId(character));
  host.dataset.petId = mapId(character);
  let instance = createPet(host, { id: mapId(character), state: 'idle', scale: fitScale(), floating: false, enableSpaceFx: true, renderMode });
  const bindPetButton = () => { const button = instance.element.querySelector('.vpet-btn'); button?.addEventListener('click', event => { /* Pointer taps are handled in onOuterUp; only keyboard activation (detail 0) toggles here, or a tap would open and close the menu at once. */ event.stopPropagation(); if (event.detail === 0 && !exam && !disabled && enabled) { collapsed = !collapsed; render(); } }); };
  bindPetButton();
  /** Vertical band the pet may occupy: below a visible header, above the bottom nav. */
  const safeBand = () => {
    const view = viewport();
    // offsetParent is null for position:fixed elements, so check the box itself.
    const visible = el => { if (!el) return false; const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0 && getComputedStyle(el).visibility !== 'hidden'; };
    const header = document.querySelector('.topbar');
    const nav = document.querySelector('.bottom-nav');
    const headerRect = visible(header) ? header.getBoundingClientRect() : null;
    const navRect = visible(nav) ? nav.getBoundingClientRect() : null;
    const top = Math.max(8, headerRect && headerRect.bottom > 0 ? headerRect.bottom + 8 : 8);
    const bottom = navRect && navRect.top < view.height ? navRect.top - 8 : view.height - 8;
    return {top, bottom, navHeight: navRect ? view.height - navRect.top : 0};
  };
  let outerDrag = null;
  const place = () => {
    if (pet.hidden) return;
    const view = viewport();
    const band = safeBand();
    // The sprite may draw past its host box; lift the widget by that overflow too.
    const spriteOverflow = Math.max(0, (instance.element?.getBoundingClientRect().bottom || 0) - host.getBoundingClientRect().bottom);
    pet.style.setProperty('--pet-safe-bottom', `${Math.round(band.navHeight + 12 + spriteOverflow)}px`);
    pet.dataset.petOpen = String(!collapsed);
    // A saved or dragged position is kept inside the safe band (never over the header
    // or the bottom navigation).
    if (pet.style.top && pet.style.top !== 'auto') {
      const rect = pet.getBoundingClientRect();
      const top = Math.max(band.top, Math.min(band.bottom - rect.height, rect.top));
      if (Math.abs(top - rect.top) > 1) pet.style.top = `${top}px`;
    }
    // Measure where the pet would be without its tuck, so tucking itself never flips the overlap test.
    const hovered = pet.matches(':hover');
    const tuck = hovered ? 0 : Number(pet.dataset.tuck || 0);
    const raw = pet.getBoundingClientRect();
    const pr = {left: raw.left - tuck, right: raw.right - tuck, top: raw.top, bottom: raw.bottom, width: raw.width, height: raw.height};
    const answers = [...document.querySelectorAll('#answer-list,.question-actions,.answer-feedback,.practice-mode-primary,.question-tools')].filter(el => !el.hidden && el.offsetParent !== null);
    const overlaps = answers.some(el => { const r = el.getBoundingClientRect(); return pr.left < r.right && pr.right > r.left && pr.top < r.bottom && pr.bottom > r.top; });
    pet.classList.toggle('pet-over-content', overlaps);
    // A closed pet over buttons or answers slides half off the screen edge (still tappable) instead of covering them.
    const explaining = !pet.querySelector('[data-pet-explanation]')?.hidden;
    const onLeft = pr.left + pr.width / 2 < view.width / 2;
    const nextTuck = overlaps && collapsed && !explaining && !outerDrag ? Math.round((onLeft ? -1 : 1) * pr.width * 0.62) : 0;
    if (!hovered && nextTuck !== tuck) { pet.dataset.tuck = String(nextTuck); pet.style.translate = nextTuck ? `${nextTuck}px 0` : ''; }
    const bubble = pet.querySelector('[data-pet-bubble]');
    const br = bubble && !bubble.hidden ? bubble.getBoundingClientRect() : {width: 0, height: 0};
    const room = {top: pr.top - band.top, bottom: band.bottom - pr.bottom, left: pr.left, right: view.width - pr.right};
    const explanationEl = pet.querySelector('[data-pet-explanation]');
    if (explanationEl && !explanationEl.hidden) {
      explanationEl.style.transform = '';
      const er = explanationEl.getBoundingClientRect();
      if (er.right > view.width - 8) explanationEl.style.transform = `translateX(${Math.round(view.width - 8 - er.right)}px)`;
      else if (er.left < 8) explanationEl.style.transform = `translateX(${Math.round(8 - er.left)}px)`;
    }
    pet.dataset.petPosition = pr.left + pr.width / 2 < view.width / 2 ? 'left' : 'right';
    pet.dataset.petSide = room.top >= br.height + 18 ? 'top' : room.bottom >= br.height + 18 ? 'bottom' : room.left >= br.width + 18 ? 'left' : 'right';
  };
  const setOuterPosition = (left, top) => {
    const rect = pet.getBoundingClientRect();
    const view = viewport();
    const band = safeBand();
    const maxLeft = Math.max(8, view.width - rect.width - 8);
    const maxTop = Math.max(band.top, band.bottom - rect.height);
    pet.style.left = `${Math.max(8, Math.min(maxLeft, left))}px`;
    pet.style.top = `${Math.max(band.top, Math.min(maxTop, top))}px`;
    pet.style.right = 'auto'; pet.style.bottom = 'auto';
    requestAnimationFrame(place);
  };
  const onOuterDown = event => {
    if (exam || disabled || !enabled || event.button > 0) return;
    if (event.target.closest?.('.vpet-collapse-btn')) return;
    const tuck = Number(pet.dataset.tuck || 0);
    if (tuck) { pet.dataset.tuck = '0'; pet.style.translate = ''; }
    const rect = pet.getBoundingClientRect();
    outerDrag = {x:event.clientX, y:event.clientY, left:rect.left, top:rect.top, moved:false, pointerId:event.pointerId};
    pet.dataset.petDragging = 'true';
    host.setPointerCapture?.(event.pointerId);
    event.preventDefault(); event.stopPropagation();
  };
  const onOuterMove = event => {
    if (!outerDrag) return;
    const dx = event.clientX - outerDrag.x, dy = event.clientY - outerDrag.y;
    if (Math.hypot(dx, dy) > 6) outerDrag.moved = true;
    setOuterPosition(outerDrag.left + dx, outerDrag.top + dy);
    event.preventDefault(); event.stopPropagation();
  };
  const onOuterUp = event => {
    if (!outerDrag) return;
    const moved = outerDrag.moved;
    try { host.releasePointerCapture?.(outerDrag.pointerId); } catch {}
    outerDrag = null; delete pet.dataset.petDragging;
    if (!moved) { collapsed = !collapsed; render(); }
    else saveOuterPosition();
    event.preventDefault(); event.stopPropagation();
  };
  // Capture on the host so the whole widget (bubble included) follows the pet,
  // while a short tap still opens the menu and a drag never activates it.
  host.addEventListener('pointerdown', onOuterDown, true);
  host.addEventListener('pointermove', onOuterMove, true);
  host.addEventListener('pointerup', onOuterUp, true);
  host.addEventListener('pointercancel', onOuterUp, true);
  pet.addEventListener('keydown', event => {
    if (exam || disabled || !enabled) return;
    const step = event.shiftKey ? 40 : 12;
    const rect = pet.getBoundingClientRect();
    if (event.key === 'Home') { event.preventDefault(); pet.style.left=''; pet.style.top=''; pet.style.right='18px'; pet.style.bottom='88px'; requestAnimationFrame(place); return; }
    const deltas = {ArrowLeft:[-step,0],ArrowRight:[step,0],ArrowUp:[0,-step],ArrowDown:[0,step]}[event.key];
    if (!deltas) return;
    event.preventDefault(); setOuterPosition(rect.left+deltas[0], rect.top+deltas[1]);
  });
  const closeMenu = () => { if (!collapsed) { collapsed = true; render(); } };
  document.addEventListener('pointerdown', event => { if (!pet.contains(event.target)) closeMenu(); }, true);
  document.addEventListener('keydown', event => { if (event.key === 'Escape') closeMenu(); });
  const render = () => {
    pet.dataset.petState = state;
    pet.hidden = disabled || exam || !enabled || !onHelpPage();
    pet.inert = pet.hidden;
    const label = pet.querySelector('[data-pet-label]');
    if (label) label.textContent = labels[state] || labels.calm;
    const bubble = pet.querySelector('[data-pet-bubble]');
    if (bubble) bubble.hidden = collapsed || exam;
    pet.querySelector('[data-pet-toggle]')?.setAttribute('aria-label', collapsed ? 'Розгорнути помічника' : 'Згорнути помічника');
    requestAnimationFrame(place);
  };
  const setPetState = next => {
    state = next;
    const geminiState = { calm: 'idle', thinking: 'think', happy: 'happy', encourage: 'cheer' }[next] || 'idle';
    instance.setState(geminiState);
    render();
  };
  pet.querySelector('[data-pet-toggle]')?.addEventListener('click', () => { collapsed = !collapsed; render(); });
  const explanation = pet.querySelector('[data-pet-explanation]');
  const stepText = pet.querySelector('[data-pet-step]');
  const nextStep = pet.querySelector('[data-pet-next-step]');
  const figureBox = pet.querySelector('[data-pet-figure]');
  const referenceGuide = pet.querySelector('[data-pet-reference-guide]');
  const renderQuestionFigure = () => {
    if (!figureBox) return;
    figureBox.replaceChildren();
    if (Array.isArray(currentQuestion?.timeline) && currentQuestion.timeline.length) {
      const title = document.createElement('strong');
      title.textContent = 'Лінія часу';
      figureBox.append(title);
      const list = document.createElement('ol');
      list.className = 'pet-timeline';
      currentQuestion.timeline.forEach(item => {
        const value = typeof item === 'string' ? {label: item} : item || {};
        const row = document.createElement('li');
        const date = String(value.date || '').trim();
        const label = String(value.label || '').trim();
        row.textContent = [date, label].filter(Boolean).join(' — ');
        if (!row.textContent) return;
        list.append(row);
      });
      if (list.children.length) {
        figureBox.append(list);
        figureBox.hidden = false;
      } else figureBox.hidden = true;
      return;
    }
    const source = document.querySelector('#question-stimulus svg');
    if (source && currentQuestion?.illustration_svg) {
      const copy = source.cloneNode(true);
      copy.setAttribute('aria-label', currentQuestion.illustration_alt || 'Рисунок до завдання');
      // Content may identify one meaningful SVG element without exposing a
      // selector.  Keep the hook deliberately narrow: an integer index over
      // drawable descendants, never an arbitrary selector from content.
      const highlightIndex = currentQuestion?.figure_highlight_index;
      if (Number.isInteger(highlightIndex) && highlightIndex >= 0) {
        const drawable = [...copy.querySelectorAll('path, circle, ellipse, rect, line, polygon, polyline, text, image')]
          .filter(node => !node.closest('defs, clipPath, mask, pattern, symbol'));
        drawable[highlightIndex]?.classList.add('pet-figure-highlight');
      }
      figureBox.append(copy);
      figureBox.hidden = false;
    } else figureBox.hidden = true;
  };
  const getSteps = () => {
    if (!currentQuestion) return ['Спочатку відкрий завдання.'];
    const e = currentQuestion.detailed_explanation || currentQuestion.explanation;
    const parts = [];
    if (!attempted) parts.push(currentQuestion.hint || 'Назви правило або величину, яку перевіряє завдання.');
    else {
      if (e && typeof e === 'object' && e.given) parts.push(`Що питають і що дано: ${e.given}`);
      if (e && typeof e === 'object' && e.idea) parts.push(`Правило й ідея: ${e.idea}`);
      if (e && typeof e === 'object' && Array.isArray(e.steps)) parts.push(...e.steps.filter(Boolean));
      else if (typeof e === 'string' && e) parts.push(e);
      if (e && typeof e === 'object' && Array.isArray(e.wrong_options) && selectedAnswer !== null && e.wrong_options[selectedAnswer]) parts.push(`Твій варіант: ${e.wrong_options[selectedAnswer]}`);
      if (e && typeof e === 'object' && e.distractor_notes && selectedAnswer !== null && e.distractor_notes[String(selectedAnswer)]) parts.push(`Чому цей варіант не підходить: ${e.distractor_notes[String(selectedAnswer)]}`);
      if (e && typeof e === 'object' && e.common_mistake) parts.push(`Типова пастка: ${e.common_mistake}`);
      if (e && typeof e === 'object' && e.check) parts.push(`Перевірка: ${e.check}`);
      if (e && typeof e === 'object' && e.similar_example) parts.push(`Схожий приклад: ${e.similar_example}`);
    }
    return parts.length ? parts : ['Після спроби відкриється повний розбір завдання.'];
  };
  const showStep = () => {
    if (!explanation || !stepText) return;
    const steps = getSteps();
    stepIndex = Math.min(stepIndex, steps.length - 1);
    stepText.textContent = steps[stepIndex] || '';
    nextStep.disabled = stepIndex >= steps.length - 1;
    nextStep.textContent = stepIndex >= steps.length - 1 ? 'Розбір завершено' : 'Наступний крок';
    renderQuestionFigure();
    renderMathIn(explanation);
  };
  // An action closes the menu; the step-by-step panel opens on its own (no page jump to the in-page assistant).
  pet.querySelector('[data-pet-close-exp]')?.addEventListener('click', () => { if (explanation) explanation.hidden = true; requestAnimationFrame(place); });
  pet.querySelector('[data-pet-help]')?.addEventListener('click', () => { helped = true; stepIndex = 0; if (explanation) explanation.hidden = false; showStep(); closeMenu(); requestAnimationFrame(place); });
  nextStep?.addEventListener('click', () => { stepIndex += 1; showStep(); });
  referenceGuide?.addEventListener('click', () => { helped = true; if (typeof window.vektorOpenReference === 'function') window.vektorOpenReference(); else document.querySelector('#reference-toggle')?.click(); });
  pet.querySelector('[data-pet-hint]')?.addEventListener('click', () => { helped = true; closeMenu(); document.querySelector('#hint-button')?.click(); document.querySelector('#question-hint')?.scrollIntoView({block: 'nearest'}); });
  pet.querySelector('[data-pet-reference]')?.addEventListener('click', () => { helped = true; closeMenu(); if (typeof window.vektorOpenReference === 'function') window.vektorOpenReference(); else document.querySelector('#reference-toggle')?.click(); });
  pet.querySelector('[data-pet-ai]')?.addEventListener('click', async () => {
    if (exam || !currentQuestion) return;
    if (!attempted) {
      if (explanation && stepText) {
        explanation.hidden = false;
        stepText.textContent = 'Спочатку обери й перевір свою відповідь, а потім натисни «Пояснення ШІ».';
        if (nextStep) nextStep.disabled = true;
      }
      closeMenu();
      requestAnimationFrame(place);
      return;
    }
    helped = true;
    const button = pet.querySelector('[data-pet-ai]');
    if (button) { button.disabled = true; button.textContent = 'Думаю…'; }
    try {
      const answer = await requestAiExplanation(currentQuestion, selectedAnswer, {attempted, exam});
      if (answer && explanation && stepText) { explanation.hidden = false; stepText.textContent = answer; renderMathIn(explanation); }
      else if (!answer && stepText) stepText.textContent = 'Пояснення ШІ недоступне (немає ключа або вичерпано ліміт). Покроковий розбір нижче працює без інтернету.';
    } catch (_) { if (stepText) stepText.textContent = 'Не вдалося отримати пояснення. Офлайн-розбір залишається доступним.'; }
    if (button) { button.disabled = false; button.textContent = 'Пояснення ШІ'; }
  });
  pet.querySelector('[data-pet-disable]')?.addEventListener('click', () => {
    disabled = true; enabled = false; collapsed = true; render();
    document.dispatchEvent(new CustomEvent('vektor:pet-disable'));
  });
  const clearSavedOuterPositions = () => { try { localStorage.removeItem(POSITION_KEY); } catch { /* private mode */ } };
  pet.querySelector('[data-pet-reset-position]')?.addEventListener('click', () => { clearSavedOuterPositions(); instance.resetPosition?.(); pet.style.left=''; pet.style.top=''; pet.style.right=''; pet.style.bottom=''; requestAnimationFrame(place); });
  document.addEventListener('vektor:pet-settings', e => { const settings=e.detail||{}; enabled=settings.enabled !== false; rememberPosition = settings.rememberPosition !== false; pet.style.opacity=String(Math.max(0.4,Math.min(1,Number(settings.opacity)||1))); userScale=Math.max(2,Math.min(4,Number(settings.scale)||3)); instance.setScale(fitScale()); renderMode = settings.style==='pixel'?'pixel':'hd'; instance.setRenderMode(renderMode); render(); restoreOuterPosition(); });
  document.addEventListener('vektor:pet-reset-position', () => { clearSavedOuterPositions(); instance.resetPosition?.(); pet.style.left=''; pet.style.top=''; pet.style.right=''; pet.style.bottom=''; requestAnimationFrame(place); });
  document.addEventListener('vektor:question', e => { exam = Boolean(e.detail?.exam); helped = false; attempted = false; selectedAnswer = null; currentQuestion = e.detail?.question || null; stepIndex = 0; if (explanation) explanation.hidden = true; setPetState('thinking'); });
  document.addEventListener('vektor:answer', e => { exam = Boolean(e.detail?.exam); attempted = true; selectedAnswer = e.detail?.selected ?? null; currentQuestion = e.detail?.question || currentQuestion; const right = typeof e.detail?.correct === 'boolean' ? e.detail.correct : e.detail?.selected === e.detail?.question?.answer; setPetState(right ? 'happy' : 'encourage'); });
  document.addEventListener('vektor:page', e => { currentPage = e.detail?.page || currentPage; render(); if (onHelpPage()) restoreOuterPosition(); });
  document.addEventListener('vektor:pet-character', async e => { const next = mapId(e.detail?.id || 'atomik'); if (next === character) return; character = next; await loadPetData(next); if (character !== next) return; instance.destroy(); host.dataset.petId = next; instance = createPet(host, { id: next, state: 'idle', scale: fitScale(), floating: false, enableSpaceFx: true, renderMode }); bindPetButton(); setPetState(state); });
  let lastFit = fitScale();
  let placeQueued = false;
  const queuePlace = () => { if (placeQueued) return; placeQueued = true; requestAnimationFrame(() => { placeQueued = false; place(); }); };
  window.addEventListener('scroll', queuePlace, { passive: true });
  for (const name of ['vektor:question', 'vektor:answer', 'vektor:page']) document.addEventListener(name, () => setTimeout(queuePlace, 60));
  window.addEventListener('resize', () => { const next = fitScale(); if (next !== lastFit) { lastFit = next; instance.setScale(next); } place(); }, { passive: true });
  new MutationObserver(() => requestAnimationFrame(place)).observe(document.body, { subtree: true, attributes: true, attributeFilter: ['hidden', 'class'] });
  window.vektorPet = { wasHelped: () => helped, setCharacter: id => document.dispatchEvent(new CustomEvent('vektor:pet-character', { detail: { id } })) };
  render();
}
