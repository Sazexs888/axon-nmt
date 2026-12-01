import {renderMathIn} from './math_render.js';
import {renderCourseFigure} from './figures.js';
import {pluralUk} from './core/plural.js';

const SUBJECTS = ['math', 'ukrainian', 'history', 'english'];
const TITLES = {math: 'Математика', ukrainian: 'Українська мова', history: 'Історія України', english: 'Англійська мова'};
const OF_SUBJECT = {math: 'математики', ukrainian: 'української мови', history: 'історії України', english: 'англійської мови'};
const LESSON_FORMS = ['урок', 'уроки', 'уроків'];

// Lesson files come in two schemas; the reader only understands one.
export function normalizeLesson(lesson) {
  if (!lesson || typeof lesson !== 'object') return lesson;
  const text = value => String(value ?? '').trim();
  lesson.worked_examples = (lesson.worked_examples || []).map(example => {
    if (typeof example === 'string') return {title: example, steps: [], answer: '', check: ''};
    if (example.title || Array.isArray(example.steps)) return {title: text(example.title || example.task || example.prompt || 'Приклад'), steps: (example.steps || []).map(text).filter(Boolean), answer: text(example.answer ?? example.solution), check: text(example.check)};
    return {title: text(example.prompt || example.task || 'Приклад'), steps: [example.explanation].map(text).filter(Boolean), answer: text(example.solution ?? example.answer), check: text(example.check)};
  }).filter(example => example.title || example.steps.length);
  lesson.common_traps = (lesson.common_traps || []).map(row => typeof row === 'string' ? {trap: text(row), fix: ''} : {trap: text(row.trap || row.title || row.error), fix: text(row.fix || row.avoid || row.why || row.explanation || row.description)}).filter(row => row.trap);
  return lesson;
}
const esc = value => String(value ?? '').replace(/[&<>"']/g, ch => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]));
const urlFor = path => new URL(path, import.meta.url).href;

/**
 * Lesson illustration stored as a file (`visualization.asset`, e.g. "/data/course/math/visuals/x.svg").
 * Until 25.11.2026 (task 65) only procedural `kind` figures were shown, so 70 of 77 lessons silently lost
 * their picture. Only files inside data/course/<subject>/visuals/ are accepted; the leading slash is
 * resolved against the app folder so the path also works under /AXON/ on GitHub Pages.
 */
export function courseAssetUrl(asset, base = import.meta.url) {
  const match = /^\/?data\/course\/([a-z]+\/visuals\/[A-Za-z0-9._-]+\.svg)$/.exec(String(asset || ''));
  // Keep `../data/` literal: build_static.py rewrites it to `./data/` because the Pages build puts data/ inside app/.
  return match ? new URL(`../data/course/${match[1]}`, base).href : '';
}

export function createCourse({root, getState, saveState, onProgress = () => {}, onSubjectChange = () => {}}) {
  let subjectId = 'math';
  let syllabus = null;
  let availableIds = new Set();
  let lessonCache = new Map();
  let activeLesson = null;
  let entryMode = false;
  let entryItems = [];
  let loading = false;
  let scrollTimer = 0;

  function progress(id) {
    const state = getState();
    if (!state.courseProgress || typeof state.courseProgress !== 'object') state.courseProgress = {};
    return state.courseProgress[id] ||= {scrollTop: 0, bookmarked: false, completedAt: 0, reviewDueAt: 0, reviewStage: 0, quizCorrect: null, note: '', highlight: '', courseCards: []};
  }
  const cardDue = row => Array.isArray(row.courseCards) && row.courseCards.some(card => card?.dueAt && card.dueAt <= Date.now());

  // A slower, older request (subject switched mid-load) must not overwrite a newer one.
  let loadToken = 0;
  async function loadSyllabus(id) {
    subjectId = SUBJECTS.includes(id) ? id : 'math';
    const token = ++loadToken;
    const stale = () => token !== loadToken;
    loading = true;
    render();
    try {
      const response = await fetch(urlFor(`../data/course/${subjectId}/syllabus.json`), {cache: 'no-cache'});
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const loaded = await response.json();
      if (stale()) return;
      syllabus = loaded;
      await loadExternalDraftLessons(subjectId);
      if (stale()) return;
      let index = {};
      try { const indexResponse = await fetch(urlFor('../data/course/index.json'), {cache: 'no-cache'}); if (indexResponse.ok) index = await indexResponse.json(); } catch {}
      availableIds = new Set(index[subjectId] || []);
      for (const lessonId of (syllabus.modules || []).flatMap(module => module.id.startsWith('gemini-') ? module.lessons || [] : [])) availableIds.add(lessonId);
      await Promise.all([...availableIds].map(getLesson));
    } catch {
      if (!stale()) syllabus = null;
    } finally {
      if (!stale()) { loading = false; render(); }
    }
  }

  async function loadExternalDraftLessons(id) {
    const DRAFT_LESSONS = {english: '../data/generated/gemini/lessons_english.json', ukrainian: '../data/generated/vektor1/lessons_ukrainian.json', history: '../data/generated/vektor1/lessons_history.json'};
    const file = DRAFT_LESSONS[id];
    if (!file) return;
    try {
      const response = await fetch(urlFor(file), {cache: 'no-cache'});
      if (!response.ok) return;
      const payload = await response.json();
      const hidden = new Set(payload.hidden_ids || []);
      const lessons = (payload.lessons || []).filter(lesson => lesson.status === 'draft' && !lesson.hidden && !hidden.has(lesson.id));
      if (!lessons.length) return;
      const module = {id: `gemini-${id}`, title: 'Уроки за темами НМТ', lessons: []};
      for (const source of lessons) {
        const lesson = {
          id: source.id, subject_id: id, title: source.title || source.topic || source.id,
          estimated_minutes: source.minutes || source.estimated_minutes || 30,
          goal: source.goal || source.why || 'Закріпити тему перед практикою.',
          why_this_matters: source.goal && source.why && source.goal !== source.why ? source.why : '',
          theory: Array.isArray(source.theory) ? source.theory.map(text => typeof text === 'string' ? {heading: '', text} : {heading: text.heading || text.title || '', text: text.text || text.body || ''}) : [],
          key_dates: Array.isArray(source.key_dates) ? source.key_dates : [],
          worked_examples: (source.worked_examples || []).map(example => ({title: example.title || example.task || 'Приклад', steps: example.steps || [], answer: example.answer || '', check: example.check || ''})),
          common_traps: (source.typical_errors || source.common_traps || []).map(row => ({trap: row.error || row.trap || '', fix: row.fix || row.why || ''})),
          mini_test: (source.mini_test || source.check || []).map(item => ({prompt: item.prompt || '', choices: item.choices || [], answer: item.answer, explanation: item.explanation})),
          summary: (source.summary || source.formulas || []).map(item => typeof item === 'string' ? item : item.text || item.point || ''),
          cards: source.cards || [], status: 'draft', reviewed_at: null,
        };
        lessonCache.set(lesson.id, normalizeLesson(lesson)); module.lessons.push(lesson.id);
      }
      syllabus.modules = [...(syllabus.modules || []), module];
    } catch (error) { console.warn('Не вдалося завантажити додаткові уроки Gemini', error); }
  }

  async function getLesson(id) {
    if (lessonCache.has(id)) return lessonCache.get(id);
    const response = await fetch(urlFor(`../data/course/${subjectId}/${id}.json`), {cache: 'no-cache'});
    if (!response.ok) return null;
    const lesson = normalizeLesson(await response.json());
    lessonCache.set(id, lesson);
    return lesson;
  }

  function render() {
    if (!root) return;
    const activeProgress = activeLesson ? progress(activeLesson.id) : null;
    if (loading) { root.innerHTML = '<div class="course-loading" role="status">Завантажую план курсу…</div>'; return; }
    if (!syllabus) { root.innerHTML = '<div class="course-empty"><h2>План цього предмета ще не завантажився</h2><p>Перевір з’єднання й спробуй ще раз.</p><button class="secondary-button" data-course-action="retry">Спробувати знову</button></div>'; return; }
    if (entryMode) { renderEntryTest(); return; }
    if (activeLesson) { renderReader(activeLesson, activeProgress); return; }
    const modules = syllabus.modules || [];
    const emptyModules = [];
    const cards = modules.map(module => {
      const allIds = module.lessons || [];
      const readyIds = allIds.filter(id => availableIds.has(id) && lessonCache.has(id));
      const entries = readyIds.map(id => {
        const lesson = lessonCache.get(id);
        const p = progress(id);
        return `<li><div><b>${esc(lesson.title)}</b><small>${esc(lesson.estimated_minutes || 30)} хв</small></div><button class="course-open-button" data-course-open="${esc(id)}">${p.completedAt ? 'Повторити' : p.scrollTop > 0 ? 'Продовжити' : 'Відкрити'} →</button></li>`;
      }).join('');
      const available = readyIds.length;
      const done = readyIds.filter(id => progress(id).completedAt).length;
      const planned = Math.max(0, allIds.length - available);
      if (!available) { emptyModules.push(module.title); return ''; }
      return `<section class="course-module panel"><div class="course-module-heading"><div><div class="eyebrow">МОДУЛЬ</div><h2>${esc(module.title)}</h2></div><span class="course-count">${done}/${available} пройдено</span></div><ul class="course-lesson-list">${entries}</ul>${planned ? `<p class="course-planned-note">Ще ${planned} ${pluralUk(planned, LESSON_FORMS)} цього модуля в плані.</p>` : ''}</section>`;
    }).join('') + (emptyModules.length ? `<details class="course-module course-planned panel"><summary><span class="eyebrow">У ПЛАНІ</span> Ще ${emptyModules.length} ${pluralUk(emptyModules.length, ['модуль', 'модулі', 'модулів'])} готуються</summary><ul>${emptyModules.map(title => `<li>${esc(title)}</li>`).join('')}</ul></details>` : '');
    const total = [...availableIds].filter(id => lessonCache.has(id)).length;
    const complete = [...availableIds].filter(id => lessonCache.has(id) && progress(id).completedAt).length;
    const pending = [...availableIds].filter(id => lessonCache.has(id)).map(id => progress(id)).filter(p => p.scrollTop > 0 && !p.completedAt).length;
    const due = [...availableIds].filter(id => lessonCache.has(id) && ((progress(id).reviewDueAt && progress(id).reviewDueAt <= Date.now()) || cardDue(progress(id))));
    const duePanel = due.length ? `<section class="course-due-panel panel"><div><div class="eyebrow">ЧАС ПОВТОРИТИ</div><h2>${due.length} ${pluralUk(due.length, ['урок чекає', 'уроки чекають', 'уроків чекають'])} на повторення</h2></div><ul>${due.map(id => `<li><span>${esc(lessonCache.get(id).title)}</span><button class="course-open-button" data-course-open="${esc(id)}">Відкрити урок →</button></li>`).join('')}</ul></section>` : '';
    const entry = getState().courseProgress?.[`course-entry.${subjectId}`];
    const entrySummary = entry?.completedAt ? `<p class="course-entry-result">Вхідна перевірка: ${entry.quizCorrect} із ${entry.quizTotal || 10}. Рекомендований урок: ${esc(lessonCache.get(entry.note)?.title || 'переглянь план курсу')}.</p>` : '<p class="muted">Перевірка допоможе обрати стартовий урок. Це не оцінка й не блокує доступ до інших тем.</p>';
    root.innerHTML = `<div class="course-layout"><div class="page-intro"><div class="eyebrow">КУРС</div><h1 id="course-page-title">Освоїти з нуля</h1><p class="muted">Послідовні уроки з поясненнями, прикладами й короткими перевірками. Матеріали ще проходять перевірку вчителем — якщо помітиш неточність, напиши нам.</p><label class="course-subject-select">Предмет<select data-course-subject>${SUBJECTS.map(id => `<option value="${id}" ${id === subjectId ? 'selected' : ''}>${TITLES[id]}</option>`).join('')}</select></label></div>${total ? `<section class="course-entry panel"><div><div class="eyebrow">З ЧОГО ПОЧАТИ</div><h2>Коротка вхідна перевірка</h2>${entrySummary}</div><button class="secondary-button" data-course-action="entry-start">${entry?.completedAt ? 'Пройти ще раз' : 'Перевірити знання →'}</button></section>` : `<section class="course-entry panel"><div><div class="eyebrow">З ЧОГО ПОЧАТИ</div><h2>Коротка вхідна перевірка</h2><p class="muted">З’явиться, коли будуть готові уроки й запитання для цього предмета.</p></div><button class="secondary-button" disabled>Ще готується</button></section>`}<section class="course-progress-card panel"><div><span class="eyebrow">ТВІЙ РУХ</span><strong>${complete} із ${total}</strong><span>доступних уроків пройдено</span></div><div><strong>${pending}</strong><span>${pluralUk(pending, ['урок можна продовжити', 'уроки можна продовжити', 'уроків можна продовжити'])}</span></div></section>${duePanel}<p class="course-draft-note">Зараз у курсі ${total} ${pluralUk(total, ['готовий урок', 'готові уроки', 'готових уроків'])} з ${OF_SUBJECT[subjectId]}.</p>${cards}<p class="course-disclaimer">Курс допомагає організувати підготовку, але не обіцяє конкретного результату. Він зберігає поступ на цьому пристрої.</p></div>`;
  }

  function renderReader(lesson, p) {
    const theory = (lesson.theory || []).map(section => `<section class="course-theory-section">${section.heading ? `<h2>${esc(section.heading)}</h2>` : ''}${String(section.text || '').split(/\n\n+/).map(paragraph => `<p>${esc(paragraph)}</p>`).join('')}</section>`).join('');
    const stimulus = lesson.stimulus ? `<section class="course-stimulus"><h2>${esc(lesson.stimulus.title || 'Текст для читання')}</h2><p>${esc(lesson.stimulus.text || '')}</p><small>${esc(lesson.stimulus.attribution || '')}</small></section>` : '';
    const dates = (lesson.key_dates || []).map(row => {
      if (typeof row === 'string') { const [when, ...rest] = row.split(' — '); return rest.length ? `<li><b>${esc(when)}</b> — ${esc(rest.join(' — '))}</li>` : `<li>${esc(row)}</li>`; }
      return row && (row.date || row.year) ? `<li><b>${esc(row.date || row.year)}</b> — ${esc(row.event || row.text || '')}</li>` : '';
    }).join('');
    const examples = (lesson.worked_examples || []).map(example => {
      const heading = example.title || example.prompt || 'Приклад';
      const ans = example.answer || example.solution || '';
      const note = example.check || example.explanation || '';
      return `<article class="course-example"><h3>${esc(heading)}</h3>${example.steps?.length ? `<ol>${example.steps.map(step => `<li>${esc(step)}</li>`).join('')}</ol>` : ''}${ans ? `<p><b>Відповідь:</b> ${esc(ans)}</p>` : ''}${note ? `<p><b>Пояснення:</b> ${esc(note)}</p>` : ''}</article>`;
    }).join('');
    const traps = (lesson.common_traps || []).map(row => `<li><b>${esc(row.trap)}</b>${row.fix ? ` ${esc(row.fix)}` : ''}</li>`).join('');
    const questions = (lesson.mini_test || []).map((item, index) => `<fieldset class="course-question"><legend>${index + 1}. ${esc(item.prompt)}</legend>${(item.choices || []).map((choice, i) => `<label><input type="radio" name="course-q-${index}" value="${i}"><span>${esc(choice)}</span></label>`).join('')}</fieldset>`).join('');
    const summary = (lesson.summary || []).map(item => `<li>${esc(typeof item === 'string' ? item : item.text || item.point || '')}</li>`).join('');
    const cards = (lesson.cards || []).map((card, index) => `<details class="course-flashcard"><summary>${esc(card.front)}</summary><div><p>${esc(card.back)}</p><div class="course-card-ratings"><button class="text-button" data-course-card-rating="unknown" data-card-index="${index}">Потрібно повторити</button><button class="text-button" data-course-card-rating="known" data-card-index="${index}">Знаю → повторити пізніше</button></div></div></details>`).join('');
    let visualMarkup = '';
    try { if (lesson.visualization?.kind) visualMarkup = renderCourseFigure(lesson.visualization, lesson.title); } catch { visualMarkup = ''; }
    const assetUrl = visualMarkup ? '' : courseAssetUrl(lesson.visualization?.asset);
    if (assetUrl) visualMarkup = `<img class="course-visual-img" src="${esc(assetUrl)}" alt="${esc(lesson.visualization.alt || lesson.title)}" loading="lazy" decoding="async">`;
    const visual = visualMarkup ? `<figure class="course-visual"><div class="course-svg">${visualMarkup}</div><figcaption>${esc(lesson.visualization.caption || '')}</figcaption></figure>` : '';
    root.innerHTML = `<article class="course-reader" data-course-reader="${esc(lesson.id)}"><div class="course-reader-top"><button class="text-button" data-course-action="back">← До плану курсу</button><button class="course-bookmark ${p.bookmarked ? 'is-saved' : ''}" data-course-action="bookmark" aria-pressed="${p.bookmarked}">${p.bookmarked ? 'Закладку збережено' : 'Зберегти закладку'}</button></div><div class="course-reader-heading"><div class="eyebrow">${esc(TITLES[lesson.subject_id])} · ${esc(lesson.estimated_minutes || 30)} ХВ</div><h1 id="course-page-title">${esc(lesson.title)}</h1><p class="course-goal">${esc(lesson.goal)}</p>${lesson.why_this_matters && lesson.why_this_matters !== lesson.goal ? `<p>${esc(lesson.why_this_matters)}</p>` : ''}</div>${visual}<div class="course-reader-tools"><button class="secondary-button" data-course-action="highlight">Зберегти виділений фрагмент</button><span class="muted">Виділи потрібні слова в тексті уроку</span></div>${p.highlight ? `<aside class="course-saved-highlight"><b>Моє виділення</b><p>${esc(p.highlight)}</p><button class="text-button" data-course-action="clear-highlight">Прибрати</button></aside>` : ''}<div class="course-reading-column">${theory}${dates ? `<section class="course-key-dates"><h2>Ключові дати</h2><ul>${dates}</ul></section>` : ''}${stimulus}${examples ? `<section><h2>Розібрані приклади</h2>${examples}</section>` : ''}${traps ? `<section><h2>Типові пастки</h2><ul>${traps}</ul></section>` : ''}<section class="course-mini-test"><h2>Коротка перевірка</h2><p>Відповіді перевіряться після натискання кнопки.</p>${questions}<button class="secondary-button" data-course-action="check-quiz">Перевірити відповіді</button><div class="course-quiz-result" aria-live="polite"></div></section>${summary ? `<section><h2>Коротко</h2><ul class="course-summary">${summary}</ul></section>` : ''}${cards ? `<section class="course-cards"><h2>Картки для повторення</h2><p>Відкрий відповідь і познач, чи пам’ятаєш її.</p>${cards}</section>` : ''}<label class="course-note-label">Моя нотатка<textarea data-course-note maxlength="4000" placeholder="Запиши власне пояснення або питання до вчителя">${esc(p.note)}</textarea><small>Нотатка зберігається лише на цьому пристрої.</small></label><button class="primary-button course-complete" data-course-action="complete">${p.completedAt ? 'Урок уже позначено пройденим' : 'Позначити урок пройденим'}</button><p class="course-completion-note">Позначка — твоя власна відмітка, а не оцінка вчителя.</p>${p.completedAt && nextLessonId(lesson.id) ? `<button class="secondary-button course-next-lesson" data-course-open="${esc(nextLessonId(lesson.id))}">Наступний урок: ${esc(lessonCache.get(nextLessonId(lesson.id))?.title || '')} →</button>` : ''}</div></article>`;
    renderMathIn(root);
    const container = root.querySelector('.course-reader');
    if (p.scrollTop > 0) requestAnimationFrame(() => window.scrollTo({top: p.scrollTop, behavior: 'instant'}));
  }

  /** The next ready lesson in syllabus order: finishing a lesson used to end in a dead end. */
  function nextLessonId(id) {
    const order = (syllabus?.modules || []).flatMap(module => module.lessons || []).filter(row => availableIds.has(row) && lessonCache.has(row));
    const index = order.indexOf(id);
    return index >= 0 ? order[index + 1] || '' : '';
  }

  function renderEntryTest() {
    const lessons = [...availableIds].map(id => lessonCache.get(id)).filter(Boolean);
    const bank = lessons.flatMap(lesson => (lesson.mini_test || []).map(question => ({...question, lessonId: lesson.id})));
    entryItems = bank.length <= 10 ? bank : Array.from({length: 10}, (_, i) => bank[Math.floor(i * (bank.length - 1) / 9)]);
    root.innerHTML = `<section class="course-entry-test"><button class="text-button" data-course-action="entry-cancel">← До плану курсу</button><div class="page-intro"><div class="eyebrow">БЕЗ БЛОКУВАНЬ</div><h1 id="course-page-title">Перевірка перед стартом</h1><p class="muted">${entryItems.length} ${pluralUk(entryItems.length, ['запитання', 'запитання', 'запитань'])} з уроків ${OF_SUBJECT[subjectId]}. Результат лише підкаже, з чого почати; усі уроки залишаться відкритими.</p></div>${entryItems.map((q, index) => `<fieldset class="course-question panel"><legend>${index + 1}. ${esc(q.prompt)}</legend>${(q.choices || []).map((choice, i) => `<label><input type="radio" name="entry-q-${index}" value="${i}"><span>${esc(choice)}</span></label>`).join('')}</fieldset>`).join('')}<button class="primary-button" data-course-action="entry-submit">Показати рекомендацію</button><div class="course-entry-result" aria-live="polite"></div></section>`;
    renderMathIn(root);
  }

  function scheduleScrollSave() {
    clearTimeout(scrollTimer);
    scrollTimer = setTimeout(() => {
      // The listener is global: only the lesson actually on screen may record its position.
      if (!activeLesson || !root?.isConnected || !root.querySelector('.course-reader') || root.closest('.page:not(.active)') || root.offsetParent === null) return;
      progress(activeLesson.id).scrollTop = Math.max(0, window.scrollY);
      saveState();
    }, 300);
  }

  async function openLesson(id) {
    let lesson = lessonCache.get(id);
    if (!lesson) lesson = await getLesson(id);
    if (!lesson) return;
    activeLesson = lesson;
    render();
    onProgress();
    window.scrollTo({top: 0, behavior: 'smooth'});
  }

  function closeLesson() { activeLesson = null; render(); window.scrollTo({top: 0, behavior: 'smooth'}); onProgress(); }

  async function start(id = subjectId) { activeLesson = null; await loadSyllabus(id); }

  function bind() {
    window.addEventListener('scroll', scheduleScrollSave, {passive: true});
    root?.addEventListener('input', event => {
      if (event.target.matches('[data-course-note]') && activeLesson) { progress(activeLesson.id).note = event.target.value.slice(0, 4000); saveState(); }
    });
    root?.addEventListener('change', event => {
      if (event.target.matches('[data-course-subject]')) { subjectId = event.target.value; onSubjectChange(subjectId); void start(subjectId); }
      if (event.target.matches('[data-course-note]') && activeLesson) { progress(activeLesson.id).note = event.target.value.slice(0, 4000); saveState(); }
    });
    root?.addEventListener('click', async event => {
      const button = event.target.closest('[data-course-action],[data-course-open]');
      if (!button) return;
      if (button.dataset.courseOpen) { await openLesson(button.dataset.courseOpen); return; }
      const p = activeLesson ? progress(activeLesson.id) : null;
      switch (button.dataset.courseAction) {
        case 'retry': void start(subjectId); break;
        case 'entry-start': entryMode = true; render(); break;
        case 'entry-cancel': entryMode = false; render(); break;
        case 'entry-submit': {
          const picks = entryItems.map((_, index) => root.querySelector(`[name="entry-q-${index}"]:checked`));
          if (picks.some(pick => !pick)) { root.querySelector('.course-entry-result').textContent = `Дай відповідь на всі ${entryItems.length} запитань або повернися до плану.`; break; }
          const wrongLessons = entryItems.filter((item, index) => Number(picks[index].value) !== item.answer).map(item => item.lessonId);
          const recommended = wrongLessons[0] || entryItems.at(-1)?.lessonId || [...availableIds][0];
          const correct = entryItems.length - wrongLessons.length;
          const entryProgress = progress(`course-entry.${subjectId}`);
          entryProgress.quizCorrect = correct; entryProgress.quizTotal = entryItems.length; entryProgress.note = recommended; entryProgress.completedAt = Date.now(); saveState();
          root.querySelector('.course-entry-result').innerHTML = `<h2>${correct} із ${entryItems.length}</h2><p>Почни з уроку «${esc(lessonCache.get(recommended)?.title || 'перший доступний урок')}». Якщо хочеш, можеш обрати будь-який інший у плані.</p><button class="primary-button" data-course-recommend="${esc(recommended)}">Відкрити рекомендований урок →</button>`;
          break;
        }
        case 'back': closeLesson(); break;
        case 'bookmark': p.bookmarked = !p.bookmarked; saveState(); render(); break;
        case 'complete': p.completedAt ||= Date.now(); p.scrollTop = 0; saveState(); render(); break;
        case 'highlight': {
          const selected = window.getSelection()?.toString().trim().slice(0, 500) || '';
          if (selected) { p.highlight = selected; saveState(); render(); }
          else {
            // Temporary hint: the button gets its own label back instead of keeping the warning forever.
            button.textContent = 'Спершу виділи фрагмент тексту';
            setTimeout(() => { if (button.isConnected) button.textContent = 'Зберегти виділений фрагмент'; }, 2500);
          }
          break;
        }
        case 'clear-highlight': p.highlight = ''; saveState(); render(); break;
        case 'check-quiz': {
          const questions = activeLesson.mini_test || [];
          const picks = questions.map((_, index) => root.querySelector(`[name="course-q-${index}"]:checked`));
          const answered = picks.filter(Boolean).length;
          if (answered !== questions.length) { root.querySelector('.course-quiz-result').textContent = `Дай відповідь на всі ${questions.length} запитань, тоді перевір результат.`; break; }
          const correct = questions.reduce((sum, q, i) => sum + Number(Number(picks[i].value) === q.answer), 0);
          p.quizCorrect = correct;
          const passed = correct >= Math.ceil(questions.length * 0.8);
          const intervalDays = passed ? [1, 3, 7, 14][p.reviewStage] : 1;
          const nextStage = passed ? Math.min(3, p.reviewStage + 1) : 0;
          p.reviewStage = nextStage;
          p.reviewDueAt = Date.now() + intervalDays * 86400000;
          saveState();
          // Mark the options themselves: the list below alone did not show which choice was right.
          questions.forEach((q, i) => {
            root.querySelectorAll(`[name="course-q-${i}"]`).forEach(input => {
              const label = input.closest('label');
              label?.classList.toggle('is-correct-option', Number(input.value) === q.answer);
              label?.classList.toggle('is-wrong-option', input.checked && Number(input.value) !== q.answer);
            });
          });
          const result = root.querySelector('.course-quiz-result');
          result.innerHTML = `<strong>${correct} із ${questions.length}</strong><ol>${questions.map((q, i) => {
            const pickedIdx = Number(picks[i].value);
            const isOk = pickedIdx === q.answer;
            const wrongIndices = (q.choices || []).map((_, idx) => idx).filter(idx => idx !== q.answer);
            const wrongPos = wrongIndices.indexOf(pickedIdx);
            const wrongNote = !isOk && Array.isArray(q.explanation?.wrong_options) && wrongPos >= 0 ? q.explanation.wrong_options[wrongPos] : '';
            const typical = !isOk && q.explanation?.typical_error ? ` Типова помилка: ${q.explanation.typical_error}` : '';
            const expText = typeof q.explanation === 'string' ? q.explanation : `${q.explanation?.idea || ''} ${(q.explanation?.steps || []).join(' ')} ${q.explanation?.answer || ''}`;
            return `<li class="${isOk ? 'is-correct' : 'is-wrong'}"><b>${isOk ? 'Правильно.' : `Неправильно: обрано «${esc(q.choices?.[pickedIdx] ?? '')}».`}</b> ${esc(wrongNote ? wrongNote + ' ' : '')}${esc(expText)}${esc(typical)}</li>`;
          }).join('')}</ol>`;
          renderMathIn(result);
          break;
        }
      }
    });
    root?.addEventListener('click', event => {
      const rating = event.target.closest('[data-course-card-rating]');
      if (rating && activeLesson) {
        const card = progress(activeLesson.id).courseCards[Number(rating.dataset.cardIndex)] ||= {stage: 0, dueAt: 0, lastRating: ''};
        const known = rating.dataset.courseCardRating === 'known';
        const days = known ? [1, 3, 7, 14][card.stage] : 1;
        card.stage = known ? Math.min(3, card.stage + 1) : 0; card.lastRating = known ? 'known' : 'unknown'; card.dueAt = Date.now() + days * 86400000;
        saveState(); rating.textContent = known ? `Готово · повторити через ${days} дн.` : 'Збережено · повторити завтра';
      }
      const button = event.target.closest('[data-course-recommend]');
      if (button) { entryMode = false; void openLesson(button.dataset.courseRecommend); }
    });
  }
  bind();
  return {start, render, get activeLesson() { return activeLesson; }, dueCount: () => Object.values(getState().courseProgress || {}).filter(row => (row?.reviewDueAt && row.reviewDueAt <= Date.now()) || cardDue(row || {})).length};
}
