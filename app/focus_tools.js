/* Focus mode and the local reference drawer. Everything here is local and
   deliberately uses textContent so learner data never becomes markup. */
const practice = document.querySelector('#page-practice');
const focusButton = document.querySelector('#focus-toggle');
const focusExit = document.querySelector('#focus-exit');
const focusBar = document.querySelector('#focus-exit-bar');
const drawer = document.querySelector('#reference-drawer');
const drawerBody = document.querySelector('#reference-body');
const drawerSearch = document.querySelector('#reference-search');
const topicTab = document.querySelector('[data-reference-tab="topic"]');
let current = {subjectId:'math', topic:'', topicTitle:'Поточна тема', exam:false};
let referenceTab = 'topic';
const GEMINI_REFERENCE_NAMES = {ukrainian:['ukr_stress_dict','ukr_paronyms','ukr_phraseology','ukr_government'], history:['hist_persons','hist_monuments'], math:['math']};
const GEMINI_REFERENCE_GROUPS = {ukr_stress_dict:'Наголоси', ukr_paronyms:'Пароніми', ukr_phraseology:'Фразеологізми', ukr_government:'Керування', hist_persons:'Персоналії', hist_monuments:'Пам’ятки', math:'Математика'};
const joinFacts = (...parts) => parts.flat().filter(Boolean).join(' · ');
/** One readable card per reference entry, whatever the source schema. */
function geminiReferenceSection(item, name) {
  if (item.word) return {title: item.word, rule: item.note || ''};
  if (item.pair) return {title: item.pair.join(' / '), rule: (item.meanings || []).map((m, i) => `${item.pair[i]} — ${m}`).join('; '), examples: item.examples || []};
  if (item.phrase) return {title: item.phrase, rule: joinFacts(item.meaning, item.synonym && `синонім: ${item.synonym}`), examples: item.example ? [item.example] : []};
  if (item.wrong && item.right) return {title: `${item.right}  (не «${item.wrong}»)`, rule: item.note || ''};
  if (item.name && item.years) return {title: `${item.name} (${item.years})`, rule: joinFacts(item.period, item.role, Array.isArray(item.key_facts) ? item.key_facts : [item.key_facts])};
  if (item.name) return {title: item.name, rule: joinFacts(item.date, item.place, item.style, item.author && `автор: ${item.author}`, item.description || item.significance)};
  if (item.title || item.topic) return {...item, rule: item.rule || item.description || item.text || ''};
  const readable = Object.entries(item || {}).filter(([key]) => !['id','status','source'].includes(key)).map(([key, value]) => `${Array.isArray(value) ? value.join(', ') : String(value)}`).join(' · ');
  return {title: GEMINI_REFERENCE_GROUPS[name] || name, rule: readable};
}
let focusBeforeDrawer = null;
const referenceCache = new Map();
const referenceUrl = { math:'../data/reference/math.json', ukrainian:'../data/reference/ukrainian.json', history:'../data/reference/history.json', english:'../data/reference/english.json' };
const SUBJECT_REFERENCE = {
  math: [
    ['Алгоритм', 'Випиши дані й запитання, обери формулу, виконай обчислення, перевір знак та одиниці.'],
    ['Алгебра', 'Для ax + b = c перенеси сталі, зведи подібні й поділи на коефіцієнт при x. У дробах спочатку перевір знаменники.'],
    ['Геометрія', 'Площа трикутника S = ah / 2; довжина кола l = 2πr; теорема Піфагора a² + b² = c².']
  ],
  ukrainian: [
    ['Орфографія', 'Перевір наголос, будову слова й словникові винятки. Не плутай правило з механічним запам’ятовуванням одного прикладу.'],
    ['Синтаксис', 'Знайди граматичні основи, визнач межі частин і лише потім обирай розділовий знак.'],
    ['Мовні норми', 'Порівнюй варіанти в однаковому контексті: закінчення, керування та лексичне значення мають узгоджуватися.']
  ],
  history: [
    ['Хронологія', 'Розклади події за датами, а не за підказкою у формулюванні. Перевір століття й послідовність причин та наслідків.'],
    ['Причини й наслідки', 'Відокремлюй безпосередню причину від довгострокової передумови; підтверджуй висновок подією з умови.'],
    ['Постаті', 'Зіставляй діяча з конкретною подією, посадою та періодом, а не лише з приблизною епохою.']
  ],
  english: [
    ['Reading', 'Read the question first, then locate the exact sentence in the text. Do not infer more than the text says.'],
    ['Grammar', 'Check the subject, tense and connector before choosing an option. Read the complete sentence aloud silently.'],
    ['Vocabulary', 'Use the surrounding words and part of speech; a familiar translation may still be wrong in this context.']
  ]
};

function hiddenShell(on) {
  document.querySelectorAll('.sidebar,.topbar,.bottom-nav,.practice-intro,.quiz-builder,.practice-aside').forEach(node => {
    node.inert = on;
    node.setAttribute('aria-hidden', String(on));
  });
}
function setFocus(on) {
  document.body.classList.toggle('focus-mode', on);
  document.body.dataset.focus = String(on);
  focusButton?.setAttribute('aria-pressed', String(on));
  if (focusButton) focusButton.textContent = on ? 'Показати все' : 'Сховати все';
  if (focusBar) focusBar.hidden = !on;
  hiddenShell(on);
  try { localStorage.setItem('vektor-focus-mode', on ? '1' : '0'); } catch { /* private mode */ }
}
function make(tag, text, className='') {
  const el = document.createElement(tag);
  if (className) el.className = className;
  if (text) el.textContent = text;
  return el;
}
async function loadGeminiReference(subjectId) {
  if (!referenceUrl[subjectId]) return [];
  if (referenceCache.has(subjectId)) return referenceCache.get(subjectId);
  try {
    const response = await fetch(referenceUrl[subjectId], {cache:'no-cache'});
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const data = await response.json();
    const sections = Array.isArray(data.sections) ? data.sections : [];
    referenceCache.set(subjectId, sections);
    return sections;
  } catch (_) {
    referenceCache.set(subjectId, []);
    return [];
  }
}

async function renderReference() {
  if (!drawerBody) return;
  const normApostrophe = text => String(text).replace(/\u0301/g, '').replace(/[’ʼ`´]/g, "'");
  const query = normApostrophe((drawerSearch?.value || '').trim().toLocaleLowerCase('uk'));
  drawerBody.replaceChildren();
  let sections = [];
  if (referenceTab === 'gemini') {
    const names = GEMINI_REFERENCE_NAMES[current.subjectId] || [];
    for (const name of names) {
      const data = await window.vektorLoadGeminiReference?.(name);
      const payload = data?.data || {};
      const list = payload.items || payload.sections || [];
      const group = GEMINI_REFERENCE_GROUPS[name] || name;
      sections = sections.concat(list.map(item => ({...geminiReferenceSection(item, name), group})));
    }
    const seen = new Set();
    sections = sections.filter(item => { const key = `${item.title || ''}\u0000${item.rule || ''}`; if (seen.has(key)) return false; seen.add(key); return true; });
  }
  if (referenceTab !== 'gemini') {
    if (referenceTab === 'exam') {
      if (current.subjectId === 'math') {
        if (!query) {
          const sheetHost = make('div', '', 'reference-sheet-wrap');
          drawerBody.append(sheetHost);
          try {
            const { renderOfficialNmtSheet } = await import('./nmt_math_sheet.js');
            renderOfficialNmtSheet(sheetHost);
          } catch (_) {
            /* fallback to JSON cards below */
          }
          sections = [];
        } else {
          const officialMathRef = await loadGeminiReference('math');
          sections = officialMathRef.length ? officialMathRef : [];
        }
      } else {
        sections = [['Офіційний довідник', 'На реальному НМТ із цього предмета довідкові матеріали не надаються. У тренувальному режимі скористайся вкладкою «Ця тема».']];
      }
    } else {
      sections = [
        ['Поточна тема', current.topicTitle || 'Тема завдання'],
        ['З чого почати', 'Прочитай, що саме потрібно знайти, випиши відомі величини й обери правило, яке пов’язує їх із відповіддю.'],
        ...(current.subjectId === 'math' ? [['Повний бланк НМТ', 'Усі офіційні формули НМТ (таблиця квадратів, алгебра, похідна, тригонометрія, геометрія) дивись на вкладці «Як на іспиті».']] : []),
        ['Типова помилка', 'Не підмінюй умову здогадкою. Перевір одиниці, знак і відповідність кожного кроку запитанню.'],
        ...(SUBJECT_REFERENCE[current.subjectId] || [])
      ];
    }
  }
  if (referenceTab === 'topic' && referenceUrl[current.subjectId]) {
    const loaded = await loadGeminiReference(current.subjectId);
    if (query) {
      sections = [...sections, ...loaded];
    } else {
      const topicWords = `${current.topic || ''} ${current.topicTitle || ''}`.toLocaleLowerCase('uk').replace(/[^\p{L}\p{N}\s]/gu, ' ');
      const filtered = loaded.filter(item => !topicWords.trim() || `${item.topic || ''} ${item.title || ''} ${(item.skill_tags || []).join(' ')}`.toLocaleLowerCase('uk').replace(/[^\p{L}\p{N}\s]/gu, ' ').split(/\s+/).some(word => word.length > 3 && topicWords.includes(word)));
      sections = [...sections, ...(filtered.length ? filtered : loaded)];
    }
  }
  const groups = new Map();
  for (const section of sections) {
    const item = !Array.isArray(section) && section && typeof section === 'object' ? section : null;
    const heading = item ? (item.title || item.topic || item.id) : section[0];
    const body = item ? item.rule : section[1];
    const searchHaystack = item
      ? `${heading} ${body} ${item.topic || ''} ${(item.examples || []).join(' ')} ${(item.exceptions || []).join(' ')} ${(item.table || []).flat().join(' ')} ${item.trap || ''} ${item.memory_hint || ''} ${(item.skill_tags || []).join(' ')}`
      : `${heading} ${body}`;
    if (query && !normApostrophe(searchHaystack.toLocaleLowerCase('uk')).includes(query)) continue;
    const article = make('article','', 'reference-card');
    article.append(make('h3', heading));
    article.append(make('p', body));
    if (item?.table?.length) {
      const table = document.createElement('table'); table.className = 'reference-table';
      const tbody = document.createElement('tbody');
      item.table.forEach((row, rowIndex) => {
        const tr = document.createElement('tr');
        row.forEach(cell => { const cellNode = document.createElement(rowIndex === 0 ? 'th' : 'td'); cellNode.textContent = String(cell); tr.append(cellNode); });
        tbody.append(tr);
      });
      table.append(tbody); article.append(table);
    }
    if (item?.examples?.length) article.append(make('p', `Приклади: ${item.examples.join(' · ')}`, 'reference-examples'));
    if (item?.exceptions?.length) article.append(make('p', `Винятки: ${item.exceptions.join(' · ')}`, 'reference-examples'));
    if (item?.trap) article.append(make('p', `Пастка НМТ: ${item.trap}`, 'reference-examples'));
    if (item?.memory_hint) article.append(make('p', `Як запам’ятати: ${item.memory_hint}`, 'reference-examples'));
    const groupName = item?.group;
    if (!groupName) { drawerBody.append(article); continue; }
    if (!groups.has(groupName)) groups.set(groupName, []);
    groups.get(groupName).push(article);
  }
  // «Нові довідники»: one collapsible block per dictionary, all open while searching.
  for (const [groupName, articles] of groups) {
    const block = document.createElement('details');
    block.className = 'reference-group';
    block.open = Boolean(query) || groups.size === 1;
    const summary = document.createElement('summary');
    summary.append(make('span', groupName), make('small', String(articles.length), 'reference-count'));
    block.append(summary, ...articles);
    drawerBody.append(block);
  }
  if (!drawerBody.children.length) drawerBody.append(make('p','Нічого не знайдено. Спробуй інше слово.','muted'));
  import('./math_render.js').then(m => m.renderMathIn?.(drawerBody)).catch(() => {});
}
function openReference() {
  if (!drawer) return;
  focusBeforeDrawer = document.activeElement;
  drawer.hidden = false;
  drawer.setAttribute('aria-modal','true');
  document.querySelector('#reference-toggle')?.setAttribute('aria-expanded','true');
  renderReference();
  document.dispatchEvent(new CustomEvent('vektor:reference', {detail:{topic:current.topic, subjectId:current.subjectId, exam:current.exam}}));
  if (!window.matchMedia?.('(pointer: coarse)').matches) drawerSearch?.focus({preventScroll:true});
}
function closeReference() {
  if (!drawer) return;
  drawer.hidden = true;
  drawer.removeAttribute('aria-modal');
  document.querySelector('#reference-toggle')?.setAttribute('aria-expanded','false');
  if (focusBeforeDrawer?.isConnected) focusBeforeDrawer.focus({preventScroll:true});
  focusBeforeDrawer = null;
}

focusButton?.addEventListener('click', () => setFocus(document.body.dataset.focus !== 'true'));
focusExit?.addEventListener('click', () => setFocus(false));
document.querySelector('#reference-toggle')?.addEventListener('click', () => drawer?.hidden ? openReference() : closeReference());
window.vektorOpenReference = openReference;
document.querySelector('#reference-close')?.addEventListener('click', closeReference);
drawerSearch?.addEventListener('input', renderReference);
document.querySelectorAll('[data-reference-tab]').forEach(tab => tab.addEventListener('click', () => {
  referenceTab = tab.dataset.referenceTab;
  document.querySelectorAll('[data-reference-tab]').forEach(item => { const active=item===tab; item.classList.toggle('active',active); item.setAttribute('aria-selected',String(active)); });
  renderReference();
}));
document.addEventListener('vektor:question', event => {
  const question = event.detail?.question || {};
  const wasExam = current.exam;
  current = {subjectId:question.subjectId || 'math', topic:question.topic || '', topicTitle:question.topicTitle || question.topic || 'Поточна тема', exam:Boolean(event.detail?.exam)};
  const geminiTab = document.querySelector('[data-reference-tab="gemini"]');
  if (topicTab) topicTab.hidden = current.exam;
  if (geminiTab) geminiTab.hidden = current.exam;
  if (current.exam && referenceTab !== 'exam') {
    referenceTab = 'exam';
    document.querySelectorAll('[data-reference-tab]').forEach(item => {
      const active = item.dataset.referenceTab === 'exam';
      item.classList.toggle('active', active);
      item.setAttribute('aria-selected', String(active));
    });
  } else if (wasExam && !current.exam && referenceTab === 'exam') {
    referenceTab = 'topic';
    document.querySelectorAll('[data-reference-tab]').forEach(item => {
      const active = item.dataset.referenceTab === 'topic';
      item.classList.toggle('active', active);
      item.setAttribute('aria-selected', String(active));
    });
  }
  if (!drawer?.hidden) renderReference();
});
document.addEventListener('vektor:page', event => {
  if (event.detail?.page === 'practice') {
    try { if (localStorage.getItem('vektor-focus-mode') === '1') setFocus(true); } catch { /* private mode */ }
  } else if (document.body.dataset.focus === 'true') setFocus(false);
});
document.addEventListener('keydown', event => {
  if (!drawer?.hidden && event.key === 'Tab') {
    const focusable = [...drawer.querySelectorAll('button:not([disabled]),input:not([disabled]),summary,a[href],[tabindex]:not([tabindex="-1"])')];
    if (focusable.length) {
      const first = focusable[0], last = focusable[focusable.length - 1];
      if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus(); }
      else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
    }
    return;
  }
  if (event.key === 'Escape' && !drawer?.hidden) { event.preventDefault(); closeReference(); return; }
  if (['INPUT','TEXTAREA','SELECT'].includes(document.activeElement?.tagName)) return;
  if (event.key === 'Escape' && document.body.dataset.focus === 'true') setFocus(false);
  if (event.key.toLowerCase() === 'f' && practice?.classList.contains('active')) { event.preventDefault(); setFocus(document.body.dataset.focus !== 'true'); }
  if (event.key.toLowerCase() === 'd' && practice?.classList.contains('active')) {
    if (current.exam && current.subjectId !== 'math') return;
    event.preventDefault(); openReference();
  }
});

try { setFocus(localStorage.getItem('vektor-focus-mode') === '1' && practice?.classList.contains('active')); } catch { setFocus(false); }
