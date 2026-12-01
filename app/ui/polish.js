// UI polish layer (owned by Claude). Rearranges existing controls without
// re-binding them: original buttons/inputs are *moved*, so every listener that
// app.js attached keeps working. Safe to load more than once.
import {GEMINI_THEMES} from '../gemini_themes.js';
import {escapeHTML} from '../dom.js';

const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];
const ICONS = './icons.svg';
const icon = name => `<svg aria-hidden="true"><use href="${ICONS}#${name}"/></svg>`;
const store = {
  get(key) { try { return localStorage.getItem(key); } catch { return null; } },
  set(key, value) { try { localStorage.setItem(key, value); } catch { /* private mode */ } },
};

function injectStyles() {
  if ($('link[data-ui-polish]')) return;
  const link = document.createElement('link');
  link.rel = 'stylesheet';
  link.href = new URL('./polish.css', import.meta.url).href;
  link.dataset.uiPolish = '';
  document.head.append(link);
}

/* ---------- Navigation ---------- */
const PAGE_META = {
  home: {icon: 'home'}, subjects: {icon: 'book'}, course: {icon: 'target', hint: 'Уроки з поясненнями від основ'},
  practice: {icon: 'practice', hint: 'Завдання, пробні НМТ і добірки'}, summaries: {icon: 'notes', hint: 'Коротко про головне з кожної теми'}, cards: {icon: 'cards', hint: 'Повторення й ігри зі словами'},
  planner: {icon: 'planner', hint: 'План на тиждень до НМТ'}, search: {icon: 'search', hint: 'Теми, уроки, завдання'},
  insights: {icon: 'chart', hint: 'Що вже виходить і що підтягнути'}, errors: {icon: 'flag', hint: 'Неправильні відповіді з поясненнями'},
  diagnostics: {icon: 'diagnostic', hint: 'Вхідна перевірка і причини помилок'}, settings: {icon: 'profile', hint: 'Профіль, вигляд, дані'},
};
const MORE_GROUPS = [
  ['Навчання', ['practice', 'course', 'cards', 'summaries']],
  ['Аналіз', ['insights', 'errors', 'diagnostics']],
  ['Інструменти', ['planner', 'search', 'settings']],
];
const MORE_TITLES = {diagnostics: 'Діагностичний центр', insights: 'Мій прогрес', settings: 'Налаштування'};

function enhanceSidebar() {
  const nav = $('.side-nav');
  // The short sidebar (Головна · Пошук · Мій прогрес · Усі розділи) needs no group labels.
  if (!nav || nav.dataset.uiGrouped || $('.ui-side-group', nav) || $$('.nav-item', nav).length <= 5) return;
  nav.dataset.uiGrouped = '1';
  // Distinct icons: «Курс» and «Діагностика» used to repeat «Предмети»/«Пошук».
  for (const [page, name] of [['course', 'target'], ['diagnostics', 'diagnostic']]) {
    $(`.nav-item[data-page="${page}"] use`, nav)?.setAttribute('href', `${ICONS}#${name}`);
  }
  const groups = [['Навчання', 'home'], ['Інструменти', 'summaries'], ['Аналіз', 'insights']];
  for (const [label, first] of groups) {
    const item = $(`.nav-item[data-page="${first}"]`, nav);
    if (!item) continue;
    const head = document.createElement('div');
    head.className = 'ui-side-group';
    head.setAttribute('role', 'presentation');
    head.textContent = label;
    item.before(head);
  }
  const outer = nav.previousElementSibling;
  if (outer?.classList.contains('side-label')) outer.hidden = true; // replaced by the group labels
}

function enhanceMoreMenu() {
  const grid = $('.more-menu-grid');
  if (!grid || grid.dataset.uiEnhanced) return;
  grid.dataset.uiEnhanced = '1';
  const buttons = new Map($$('button[data-page]', grid).map(b => [b.dataset.page, b]));
  const rest = [...buttons.keys()].filter(p => !MORE_GROUPS.some(([, pages]) => pages.includes(p)));
  const groups = MORE_GROUPS.map(([label, pages]) => [label, pages.filter(p => buttons.has(p))]);
  if (rest.length) groups.push(['Інше', rest]);
  for (const [label, pages] of groups) {
    if (!pages.length) continue;
    const head = document.createElement('div');
    head.className = 'ui-more-group';
    head.textContent = label;
    grid.append(head);
    for (const page of pages) {
      const button = buttons.get(page);
      const meta = PAGE_META[page] || {icon: 'arrow'};
      const title = MORE_TITLES[page] || button.textContent.trim();
      button.classList.add('ui-more-item');
      button.setAttribute('aria-label', title);
      // title may fall back to the button's own text (decoded by textContent), so escape it again (task 66).
      button.innerHTML = `<span class="ui-more-icon">${icon(meta.icon)}</span><b>${escapeHTML(title)}</b>${meta.hint ? `<small>${escapeHTML(meta.hint)}</small>` : ''}`;
      grid.append(button);
    }
  }
}

/* ---------- Practice modes ---------- */
const PRIMARY_MODES = ['learn', 'mistakes', 'bookmarks', 'flashcards', 'random20'];
const SUBJECTS = [
  ['math', 'Математика', 'Math'], ['ukrainian', 'Українська мова', 'Ukrainian'],
  ['history', 'Історія України', 'History'], ['english', 'Англійська мова', 'English'],
];

function modeLabel(mode, fullText) {
  if (/^officialExam/.test(mode)) return 'Пробний блок 2026';
  const mock = mode.match(/^mock[A-Z][a-z]+(\d+)$/);
  if (mock) return `Варіант ${mock[1]}`;
  const bank = mode.match(/^official[A-Z][a-z]+(\d{4})$/);
  if (bank) return `Банк ${bank[1]}`;
  return fullText;
}

function enhancePracticeModes() {
  const bar = $('.practice-intro .mode-switch');
  if (!bar || bar.dataset.uiGrouped) return;
  const all = $$('[data-mode]', bar);
  const secondary = all.filter(b => !PRIMARY_MODES.includes(b.dataset.mode));
  if (!secondary.length) return;
  bar.dataset.uiGrouped = '1';

  const trigger = document.createElement('button');
  trigger.type = 'button';
  trigger.className = 'mode-option ui-mode-more';
  trigger.setAttribute('aria-expanded', 'false');
  trigger.setAttribute('aria-controls', 'ui-mode-sheet');
  bar.append(trigger);

  const sheet = document.createElement('section');
  sheet.className = 'ui-mode-sheet';
  sheet.id = 'ui-mode-sheet';
  sheet.hidden = true;
  sheet.setAttribute('aria-label', 'Пробні НМТ і банки завдань');
  sheet.innerHTML = `<div class="ui-mode-sheet-head"><div><h2>Пробні НМТ і банки</h2><p>Повні варіанти з таймером — як на справжньому тесті.</p></div><button type="button" class="icon-button" data-ui-close aria-label="Закрити">×</button></div><div class="ui-mode-groups"></div>`;
  bar.closest('.page-intro').after(sheet);
  const groupsRoot = $('.ui-mode-groups', sheet);

  const used = new Set();
  for (const [id, title, key] of SUBJECTS) {
    const own = secondary.filter(b => b.dataset.mode.includes(key));
    if (!own.length) continue;
    const group = document.createElement('div');
    group.className = 'ui-mode-group';
    group.dataset.subject = id;
    group.innerHTML = `<h3>${escapeHTML(title)}</h3><div class="ui-mode-list"></div>`;
    const list = $('.ui-mode-list', group);
    // Order: block 2026 → numbered variants → banks.
    const rank = b => (/^officialExam/.test(b.dataset.mode) ? 0 : /^mock/.test(b.dataset.mode) ? 1 : 2);
    own.sort((a, b) => rank(a) - rank(b) || a.dataset.mode.localeCompare(b.dataset.mode, 'en', {numeric: true}));
    let lastRank = -1;
    for (const button of own) {
      if (rank(button) !== lastRank && rank(button) === 2) {
        const label = document.createElement('span');
        label.className = 'ui-mode-label';
        label.textContent = 'Офіційні завдання минулих років';
        list.append(label);
      }
      lastRank = rank(button);
      button.dataset.fullLabel = button.textContent.trim();
      button.textContent = modeLabel(button.dataset.mode, button.dataset.fullLabel);
      button.setAttribute('aria-label', button.dataset.fullLabel);
      list.append(button);
      used.add(button);
    }
    groupsRoot.append(group);
  }
  const other = secondary.filter(b => !used.has(b));
  if (other.length) {
    const group = document.createElement('div');
    group.className = 'ui-mode-group';
    group.innerHTML = '<h3>Загальне</h3><div class="ui-mode-list"></div>';
    for (const button of other) { button.dataset.fullLabel = button.textContent.trim(); $('.ui-mode-list', group).append(button); }
    groupsRoot.prepend(group);
  }

  const open = next => {
    sheet.hidden = !next;
    trigger.setAttribute('aria-expanded', String(next));
    if (next) ($('.mode-option.selected', sheet) || $('.mode-option:not([hidden])', sheet))?.focus({preventScroll: true});
  };
  const sync = () => {
    const chosen = secondary.find(b => b.classList.contains('selected'));
    trigger.classList.toggle('selected', Boolean(chosen));
    trigger.textContent = chosen ? chosen.dataset.fullLabel : 'Пробні НМТ';
    for (const group of $$('.ui-mode-group', sheet)) group.hidden = $$('.mode-option', group).every(b => b.hidden);
  };
  trigger.addEventListener('click', () => open(sheet.hidden));
  $('[data-ui-close]', sheet).addEventListener('click', () => { open(false); trigger.focus(); });
  sheet.addEventListener('click', event => { if (event.target.closest('[data-mode]')) open(false); });
  document.addEventListener('keydown', event => { if (event.key === 'Escape' && !sheet.hidden) { open(false); trigger.focus(); } });
  new MutationObserver(sync).observe(document.querySelector('.practice-intro').parentElement, {subtree: true, attributes: true, attributeFilter: ['class', 'hidden']});
  sync();
}

/* ---------- Settings ---------- */
const SETTINGS_TABS = [
  {id: 'profile', label: 'Профіль', icon: 'profile'},
  {id: 'look', label: 'Вигляд', icon: 'sun'},
  {id: 'helper', label: 'Помічник', icon: 'help'},
  {id: 'study', label: 'Навчання і звук', icon: 'target'},
  {id: 'data', label: 'Дані', icon: 'check'},
];
const TAB_KEY = 'vector_settings_tab_v1';

function makePanel(id, glyph, title, text) {
  const panel = document.createElement('section');
  panel.className = 'panel settings-panel';
  panel.dataset.uiPanel = id;
  panel.innerHTML = `<div class="settings-title"><span class="settings-icon">${escapeHTML(glyph)}</span><div><h3>${escapeHTML(title)}</h3><p>${escapeHTML(text)}</p></div></div>`;
  return panel;
}

function classifyPanel(panel) {
  if (panel.dataset.uiTab) return panel.dataset.uiTab;
  const c = panel.classList;
  if (c.contains('profile-panel')) return 'profile';
  if (c.contains('appearance-panel') || c.contains('typography-panel')) return 'look';
  if (c.contains('focus-sound-panel')) return 'study';
  if ($('#ai-key', panel)) return 'helper';
  if ($('#daily-goal', panel)) return 'study';
  return 'data';
}

function rowOf(control) {
  return control?.closest('.setting-row') || control;
}

function enhanceSettings() {
  const grid = $('#page-settings .settings-grid');
  if (!grid || grid.dataset.uiReady) return;
  grid.dataset.uiReady = '1';

  // 1. «Помічник»: pet rows leave «Кольори й тема» and form their own panel.
  const appearance = $('.appearance-panel', grid);
  const petIds = ['#pet-enabled', '#pet-character', '#pet-scale', '#pet-opacity', '#pet-style', '#pet-remember-position', '#pet-reset-position', '#pet-reset-settings'];
  const petRows = petIds.map(sel => rowOf($(sel, grid))).filter(Boolean);
  if (petRows.length) {
    const panel = makePanel('helper', '✧', 'Помічник', 'Персонаж, що підказує під час тренування. Під час пробного НМТ він ховається.');
    panel.dataset.uiTab = 'helper';
    panel.append(...petRows);
    (appearance || grid.firstElementChild).after(panel);
  }
  // The AI panel keeps its fields; its title describes the action, not the vendor.
  const aiPanel = $('#ai-key', grid)?.closest('.settings-panel');
  if (aiPanel) {
    const h = $('.settings-title h3', aiPanel);
    if (h) h.textContent = 'Пояснення ШІ (необов’язково)';
  }
  // 2. Backup belongs to «Дані», not to the profile card.
  const backup = $('.profile-backup', grid);
  if (backup) {
    const panel = makePanel('backup', '⇅', 'Резервна копія', 'Збережи прогрес у файл або віднови його на іншому пристрої.');
    panel.dataset.uiTab = 'data';
    const heading = $('h4', backup); heading?.remove();
    const lead = $('p:not(.privacy-note)', backup); lead?.remove();
    panel.append(...backup.childNodes);
    backup.remove();
    grid.append(panel);
  }
  // Motion lives with the other visual options.
  const motionRow = $('#motion-setting', grid)?.closest('.setting-row');
  if (appearance && motionRow) $('.setting-row', appearance)?.before(motionRow);
  const exam = $('#profile-exam-date', grid);
  if (exam) {
    const span = $('span', rowOf(exam));
    if (span && !$('.ui-setting-hint', span)) span.insertAdjacentHTML('beforeend', '<small class="ui-setting-hint">Планер не ставить завдань після цієї дати</small>');
  }

  // 3. Theme swatches.
  decorateThemes(grid);

  // 4. Tabs + search.
  const panels = $$(':scope > .settings-panel', grid);
  panels.forEach(panel => { panel.dataset.uiTab = classifyPanel(panel); });
  const tabsInUse = SETTINGS_TABS.filter(tab => panels.some(p => p.dataset.uiTab === tab.id));
  const nav = document.createElement('div');
  nav.className = 'ui-settings-nav';
  nav.innerHTML = `<div class="ui-settings-tabs" role="tablist" aria-label="Розділи налаштувань">${tabsInUse.map(tab =>
    `<button type="button" class="settings-tab" role="tab" id="settings-tab-${tab.id}" data-settings-tab="${tab.id}" aria-selected="false">${icon(tab.icon)}${tab.label}</button>`).join('')}</div>
    <input type="search" class="ui-settings-search" placeholder="Знайти налаштування" aria-label="Знайти налаштування">`;
  grid.before(nav);
  const empty = document.createElement('p');
  empty.className = 'ui-settings-empty';
  empty.hidden = true;
  empty.textContent = 'Нічого не знайдено. Спробуй інше слово.';
  grid.after(empty);
  grid.classList.add('ui-settings-ready');
  grid.setAttribute('role', 'tabpanel');

  let current = store.get(TAB_KEY);
  if (!tabsInUse.some(t => t.id === current)) current = tabsInUse[0]?.id;
  const search = $('.ui-settings-search', nav);
  const show = id => {
    current = id;
    store.set(TAB_KEY, id);
    for (const tab of $$('.settings-tab', nav)) {
      const on = tab.dataset.settingsTab === id;
      tab.setAttribute('aria-selected', String(on));
      tab.tabIndex = on ? 0 : -1;
    }
    grid.setAttribute('aria-labelledby', `settings-tab-${id}`);
    applyFilter();
  };
  const norm = s => s.toLowerCase().replace(/[’'ʼ`]/g, '').trim();
  function applyFilter() {
    const q = norm(search.value);
    let visible = 0;
    for (const panel of panels) {
      if (!q) {
        panel.hidden = panel.dataset.uiTab !== current;
        $$('.ui-row-hidden', panel).forEach(el => el.classList.remove('ui-row-hidden'));
      } else {
        const titleHit = norm($('.settings-title', panel)?.textContent || '').includes(q);
        const rows = $$('.setting-row, fieldset, .typography-grid > label, .backup-actions, .theme-groups', panel);
        let hits = 0;
        for (const row of rows) {
          const hit = titleHit || norm(row.textContent).includes(q);
          row.classList.toggle('ui-row-hidden', !hit);
          if (hit) hits++;
        }
        panel.hidden = !(titleHit || hits);
      }
      if (!panel.hidden) visible++;
    }
    nav.querySelector('.ui-settings-tabs').style.opacity = q ? '.5' : '';
    empty.hidden = visible > 0;
  }
  nav.addEventListener('click', event => {
    const tab = event.target.closest('[data-settings-tab]');
    if (!tab) return;
    search.value = '';
    show(tab.dataset.settingsTab);
  });
  nav.addEventListener('keydown', event => {
    if (!event.target.matches('.settings-tab') || !['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(event.key)) return;
    const tabs = $$('.settings-tab', nav);
    const i = tabs.indexOf(event.target);
    const next = event.key === 'Home' ? 0 : event.key === 'End' ? tabs.length - 1 : (i + (event.key === 'ArrowRight' ? 1 : -1) + tabs.length) % tabs.length;
    tabs[next].focus();
    show(tabs[next].dataset.settingsTab);
    event.preventDefault();
  });
  search.addEventListener('input', applyFilter);
  // Other screens can deep-link: location.hash = '#/settings?tab=data'.
  const fromHash = () => { const tab = (location.hash.match(/[?&]tab=([\w-]+)/) || [])[1]; if (tab && tabsInUse.some(t => t.id === tab)) show(tab); };
  addEventListener('hashchange', fromHash);
  show(current);
  fromHash();
}

function paletteColors(id) {
  const gemini = GEMINI_THEMES[id]?.tokens;
  if (gemini) return [gemini['--bg'], gemini['--surface-2'] || gemini['--surface'], gemini['--accent']];
  for (const sheet of document.styleSheets) {
    let rules;
    try { rules = sheet.cssRules; } catch { continue; }
    for (const rule of rules || []) {
      if (rule.selectorText?.split(',').some(s => s.trim() === `body[data-palette="${id}"]`)) {
        const st = rule.style;
        const bg = st.getPropertyValue('--bg').trim();
        if (bg) return [bg, st.getPropertyValue('--surface-2').trim() || st.getPropertyValue('--surface').trim(), st.getPropertyValue('--accent').trim() || st.getPropertyValue('--text').trim()];
      }
    }
  }
  return null;
}

function decorateThemes(root) {
  for (const button of $$('[data-theme-choice]', root)) {
    if ($('.ui-swatch', button)) continue;
    const colors = paletteColors(button.dataset.themeChoice);
    if (!colors) continue;
    const swatch = document.createElement('span');
    swatch.className = 'ui-swatch';
    swatch.setAttribute('aria-hidden', 'true');
    swatch.innerHTML = colors.filter(Boolean).map(c => `<i style="background:${c}"></i>`).join('');
    button.prepend(swatch);
  }
}

/* ---------- Boot ---------- */
function boot() {
  injectStyles();
  const steps = [enhanceSidebar, enhanceMoreMenu, enhancePracticeModes, enhanceSettings];
  for (const step of steps) {
    try { step(); } catch (error) { console.warn('[ui/polish]', step.name, error); }
  }
}
if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot, {once: true});
else boot();
// app.js fills some controls (pilot visibility, theme state) after its own boot.
addEventListener('load', () => setTimeout(boot, 0), {once: true});
