import {searchLearning, weeklyPlan} from './model.js';
import {emptyStateMarkup} from './dom.js';

/** Planner minutes as a person says them: «19», «менше 1» — not «18.8» with an English decimal point. */
export function planMinutes(value) {
  const minutes = Number(value);
  if (!Number.isFinite(minutes) || minutes <= 0) return '0';
  return minutes < 1 ? 'менше 1' : String(Math.round(minutes));
}

/** «Знайдено 34 результати» for the search status line; empty query → no line. */
export function searchCountText(count, query, pluralUk) {
  if (!String(query || '').trim()) return '';
  return count ? `Знайдено ${count} ${pluralUk(count, ['результат', 'результати', 'результатів'])}.` : 'Нічого не знайдено.';
}
export function createLearningTools(deps) {
  const {getContent, getState, saveState, allTopics, topicById, allFlashcards, questionById, getSubject, lessonOrPracticeButton, $, $$, escapeHTML, pluralUk, getMastery, startPractice, navigate, showToast} = deps;
const NMT_TRAPS_CHEATSHEET = [
  {
    subjectTitle: 'МАТЕМАТИКА · ЛАЙФХАКИ НМТ',
    title: 'Топ-пастки НМТ за 30 секунд',
    items: [
      'ОДЗ: у дробах знаменник ≠ 0; під коренем парного степеня ≥ 0; під логарифмом > 0, основа > 0 і ≠ 1.',
      'Нерівності: множення/ділення на від’ємне число МІНЯЄ знак нерівності; метод інтервалів — не забудь виколоті точки.',
      'Модуль: √(x²) = |x|, а не просто x! Якщо невідомий знак — розкривай із ±.',
      'Тригонометрія: sin(90°+α) = cos α (функція міняється на 90°/270°, знак — за початковою функцією).'
    ]
  },
  {
    subjectTitle: 'УКРАЇНСЬКА МОВА · ЛАЙФХАКИ НМТ',
    title: 'Топ-пастки НМТ за 30 секунд',
    items: [
      'Наголоси: ви́падок, ві́рші, завда́ння, запита́ння, чита́ння, сере́дина, о́лень, спи́на, цеме́нт, фено́мен.',
      'Кличний відмінок: Олегу (але друже, сину, пане, Олександре), Маріє, земле, Іллє.',
      'Пів: окремо з іменниками (пів Києва, пів години), але разом у складних словах із значенням «половина» (півострів, півкуля).',
      'Фразеологізми й пароніми: розрізняй «ефективний» (дієвий) і «ефектний» (вражаючий), «адрес» (вітання) і «адреса» (місце).'
    ]
  },
  {
    subjectTitle: 'ІСТОРІЯ УКРАЇНИ · ЛАЙФХАКИ НМТ',
    title: 'Топ-пастки НМТ за 30 секунд',
    items: [
      'Універсали УЦР (1917–1918): I — автономія (VI.1917), II — компроміс із Тимчасовим урядом (VII.1917), III — проголошення УНР (XI.1917), IV — незалежність (I.1918).',
      'Злука УНР і ЗУНР — 22 січня 1919 року (Софійський майдан, Київ).',
      'Гадяцький договір (1658, Виговський) vs Андрусівське перемир’я (1667, поділ по Дніпру) vs Вічний мир (1686).',
      'Не плутай Рух опору (1960–1980-ті, шістдесятники/УГГ) із подіями 1990–1991 рр. (Декларація про суверенітет 16.07.1990, Акт незалежності 24.08.1991).'
    ]
  },
  {
    subjectTitle: 'АНГЛІЙСЬКА МОВА · ЛАЙФХАКИ НМТ',
    title: 'Топ-пастки НМТ за 30 секунд',
    items: [
      'Present Perfect (have/has + V3) — результат/досвід (already, yet, since, for); Past Simple (V2) — точний час у минулому (yesterday, in 2020, ago).',
      'Незлічувані іменники (НЕ мають -s і a/an): advice, information, luggage, news, money, furniture, equipment.',
      'Умовні (Conditionals): 1st (If + Present, will + V1); 2nd (If + Past, would + V1); 3rd (If + had + V3, would have + V3).',
      'Після модальних (can, must, should) та допоміжних do/does/did завжди початкова форма дієслова (V1) без to й без -s/-ed.'
    ]
  }
];

function renderSummaries(filter = '') {
  const needle = filter.toLocaleLowerCase('uk-UA').trim();
  const traps = NMT_TRAPS_CHEATSHEET.filter(card => !needle || [card.subjectTitle, card.title, ...card.items].join(' ').toLocaleLowerCase('uk-UA').includes(needle));
  const trapsHtml = traps.map(card => `<article class="panel summary-sheet summary-traps"><div class="eyebrow">${escapeHTML(card.subjectTitle)}</div><h2>${escapeHTML(card.title)}</h2><ul>${card.items.map(x => `<li>${escapeHTML(x)}</li>`).join('')}</ul></article>`).join('');
  const topics = allTopics().filter(t => t.lesson?.summary?.length && (!needle || [t.title, ...t.lesson.summary].join(' ').toLocaleLowerCase('uk-UA').includes(needle)));
  const topicsHtml = topics.map(t => `<article class="panel summary-sheet"><div class="eyebrow">${escapeHTML(t.subjectTitle)}</div><h2>${escapeHTML(t.title)}</h2><ul>${t.lesson.summary.map(x => `<li>${escapeHTML(x)}</li>`).join('')}</ul>${lessonOrPracticeButton(t, 'Відкрити повний урок')}</article>`).join('');
  $('#summary-list').innerHTML = (trapsHtml || topicsHtml) ? (trapsHtml + topicsHtml) : emptyStateMarkup('Шпаргалок за запитом не знайдено', 'Спробуй назву теми або ключове слово з правила.', 'Перейти до предметів');
  const visuals = (getContent().visual_materials || []).filter(v => !needle || `${v.title} ${v.description} ${v.subject}`.toLocaleLowerCase('uk-UA').includes(needle));
  const pinned = new Set(getState().visualPins || []);
  let block = $('#visual-materials');
  if (!block) { block = document.createElement('section'); block.id = 'visual-materials'; block.className = 'visual-materials'; $('#summary-list').after(block); }
  block.innerHTML = `<div class="panel-heading"><div><div class="eyebrow">ВІЗУАЛЬНІ МАТЕРІАЛИ</div><h2>Карти й схеми</h2><p class="muted">Формули та короткі схеми, які зручно переглянути перед практикою.</p></div></div><div class="visual-material-grid">${visuals.length ? visuals.map(v => `<article class="panel visual-material-card"><img src="${escapeHTML(v.src)}" alt="${escapeHTML(v.alt)}" loading="lazy"><div><h3>${escapeHTML(v.title)}</h3><p class="muted">${escapeHTML(v.description)}</p><button type="button" class="subtle-button" data-visual-pin="${escapeHTML(v.id)}" aria-pressed="${pinned.has(v.id)}">${pinned.has(v.id) ? 'Закріплено' : 'Закріпити'}</button></div></article>`).join('') : '<p class="muted">Матеріалів за запитом не знайдено.</p>'}</div>`;
  block.querySelectorAll('[data-visual-pin]').forEach(button => button.addEventListener('click', () => { const id=button.dataset.visualPin; const next=new Set(getState().visualPins||[]); next.has(id)?next.delete(id):next.add(id); getState().visualPins=[...next]; saveState(); renderSummaries(filter); }));
}
function renderPlanner() {
  const date = getState().planner.examDate;
  $('#exam-date').value = date || '';
  $('#target-score').value = getState().planner.targetScore || '';
  $('#plan-minutes').value = String(getState().planner.minutesPerDay || 20);
  const daysLeft = date ? Math.max(0, Math.ceil((new Date(`${date}T00:00:00`).getTime() - new Date(new Date().toDateString()).getTime()) / 86400000)) : null;
  const countdown = date ? (daysLeft ? `До обраної дати: ${daysLeft} ${pluralUk(daysLeft, ['день', 'дні', 'днів'])}.` : 'Обрана дата вже настала або минула.') : 'Дату НМТ не задано.';
  const target = getState().planner.targetScore;
  $('#planner-countdown').textContent = `${countdown} ${target ? `Особиста ціль: ${target} балів.` : ''} Це орієнтир для плану, а не прогноз результату.`;
  const dueCount = allFlashcards().filter(card => getState().cardSchedule[card.flashId] && Number(getState().cardSchedule[card.flashId].dueAt || 0) <= Date.now()).length;
  const plan = weeklyPlan(allTopics(), getState().mastery, getState().attempts, getState().planner.minutesPerDay, dueCount, {examDate: date});
  const priorities = (getState().planner.focusTopics || []).filter(id => topicById(id));
  $('#weekly-plan').innerHTML = `${priorities.length ? `<section class="panel"><h3>Теми, які ти додав до плану</h3><ul>${priorities.map(id=>`<li>${escapeHTML(topicById(id)?.subjectTitle || '')} · ${escapeHTML(topicById(id)?.title || id)} <button class="lesson-link" data-open-lesson="${escapeHTML(id)}">Урок</button> <button class="lesson-link" data-weak-topic="${escapeHTML(id)}">5 завдань</button></li>`).join('')}</ul></section>` : ''}${plan.map((day, index) => { const date = new Date(); date.setHours(0, 0, 0, 0); date.setDate(date.getDate() + index); const label = date.toLocaleDateString('uk-UA', {weekday: 'long', day: '2-digit', month: '2-digit'}); if (day.examDay) return `<article class="panel plan-day plan-exam-day"><div class="eyebrow">${escapeHTML(label)}</div><b>День НМТ</b><span>Нового не вчимо: виспися, візьми документи й приїдь заздалегідь. Успіху!</span></article>`; if (day.afterExam) return `<article class="panel plan-day"><div class="eyebrow">${escapeHTML(label)}</div><b>Після НМТ</b><span>План на ці дні не потрібен.</span></article>`; return `<article class="panel plan-day"><div class="eyebrow">${escapeHTML(label)}</div><b>${planMinutes(day.estimatedMinutes)} / ${day.minutes} хв</b>${day.reviewCards ? `<span>${day.reviewCards} ${pluralUk(day.reviewCards, ['картка', 'картки', 'карток'])} на повторення · ${planMinutes(day.reviewCards * 0.3)} хв</span>` : ''}<ul>${day.topics.map(id => `<li>${escapeHTML(topicById(id)?.subjectTitle || '')} · ${escapeHTML(topicById(id)?.title || id)}: ${day.lessonMinutes ? `урок ${planMinutes(day.lessonMinutes)} хв + ` : ''}${planMinutes(day.questionMinutes)} хв · ${day.questionCount} ${pluralUk(day.questionCount, ['завдання', 'завдання', 'завдань'])}</li>`).join('')}</ul><button class="lesson-link" data-plan-start="${escapeHTML(day.topics[0] || '')}">Почати →</button></article>`; }).join('')}`;
  $$('[data-plan-start]').forEach(button => button.addEventListener('click', () => {
    const topic = topicById(button.dataset.planStart);
    if (!topic) { navigate('cards'); return; }
    startPractice(topic.subjectId, topic.id);
    navigate('practice');
  }));
}
function renderSearch(query = $('#global-search')?.value || '') {
  const subjectFilter = $('#search-subject')?.value || 'all';
  const results = searchLearning(getContent(), query, subjectFilter).filter(result => {
    if (result.kind !== 'question') return true;
    const question = questionById(result.question);
    const isSourcedOfficial = Boolean(question && /^(?:ucocyao-nmt-|zno-)/.test(String(question.source || '')));
    if (!isSourcedOfficial) return true;
    const mastery = getMastery(topicById(question.topic) || {id: question.topic});
    return mastery.n >= 3 && mastery.p >= 0.8;
  });
  const count = $('#search-count');
  if (count) { count.textContent = searchCountText(results.length, query, pluralUk); count.hidden = !count.textContent; }
  $('#search-results').innerHTML = results.length ? results.map(r => `<article class="search-result"><div><small>${r.kind === 'lesson' ? 'УРОК / ШПАРГАЛКА' : r.kind === 'card' ? 'КАРТКА' : 'ЗАВДАННЯ'} · ${escapeHTML(topicById(r.topic)?.subjectTitle || getSubject(r.subject)?.title || '')}</small><b>${escapeHTML(r.title)}</b></div><button class="subtle-button" ${r.kind === 'lesson' ? `data-open-lesson="${escapeHTML(r.topic)}"` : r.kind === 'question' ? `data-open-question="${escapeHTML(r.question)}"` : `data-open-card-search="${escapeHTML(r.card)}"`}>${r.kind === 'lesson' ? 'Відкрити урок' : r.kind === 'card' ? 'Відкрити картки' : 'Відкрити завдання'}</button></article>`).join('') : emptyStateMarkup(query.trim() ? 'Нічого не знайдено' : 'Знайди потрібний матеріал', query.trim() ? 'Спробуй інше слово або коротшу частину назви.' : 'Введи назву теми, уроку чи ключове слово.', 'Переглянути предмети');
}
    return {renderSummaries, renderPlanner, renderSearch};
}
