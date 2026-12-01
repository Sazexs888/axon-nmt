import {advanceCardQueue, countedSeconds, countUk, FORMS, hasPurpose, reviewLeitner, selectCardSession} from './model.js';
import {canonicalVocabKey, recordVocabOutcome, summarizeVocabMastery} from './vocab_mastery.js';

export function questionFlashcards(questions, cardSchedule = {}) {
  return questions.filter(q => {
    const isScheduledError=Boolean(cardSchedule[`question:${q.id}`]);
    const ordinary=hasPurpose(q,'practice')&&!hasPurpose(q,'exam')&&!hasPurpose(q,'lesson_check');
    if (!(ordinary||isScheduledError)) return false;
    if (q.type === 'short_answer') return (typeof q.answer === 'string' && q.answer.trim() !== '') || Number.isFinite(q.answer);
    if (q.type === 'matching') return Array.isArray(q.left) && Array.isArray(q.right) && q.answer && typeof q.answer === 'object' && !Array.isArray(q.answer);
    return ['single_choice','cloze_choice',undefined].includes(q.type)&&Array.isArray(q.choices)&&Number.isInteger(q.answer)&&q.answer>=0&&q.answer<q.choices.length;
  }).map(q=>{
    let answer;
    if (q.type === 'short_answer') {
      answer = [q.answer, ...(Array.isArray(q.accepted_answers) ? q.accepted_answers : [])].map(String).join(' / ');
    } else if (q.type === 'matching') {
      const pairs = Object.entries(q.answer).map(([leftIndex,rightIndex]) => {
        const left = q.left[Number(leftIndex)];
        const right = q.right[Number(rightIndex)];
        return left === undefined || right === undefined ? null : `${left} → ${right}`;
      });
      if (pairs.some(pair => pair === null)) return null;
      answer = pairs.join('\n');
    } else {
      answer = q.choices[q.answer];
    }
    return {id:`question:${q.id}`,flashId:`question:${q.id}`,familyId:`question:${q.id}`,subject:q.subjectId,topic:q.topic,deckId:q.topic,front:q.prompt,back:`${answer}${q.explanation ? `\n\n${q.explanation}` : ''}`,status:q.status};
  }).filter(Boolean);
}

export function createCardsController(deps) {
  const {getContent, getState, isPilotRequested, allQuestions, topicById, localDayKey, $, $$, escapeHTML, showToast, saveState, pluralUk} = deps;
let activeCards = [];
let activeCard = null;
let activeNewIds = new Set();
let activeReviewIds = new Set();
let activeSessionReviewCount = 0;
let activeCardSessionStats = {rated: 0, unknown: 0, hard: 0, known: 0};
let activeCardStartedAt = 0;
let activeCardSessionFinalized = false;
  let gameTimer = null;
let cardGamesModule = null;
const loadCardGames = () => cardGamesModule ||= import('./card_games.js');
// Two vocabulary sources name the same themes differently: show one deck per theme.
const VOCAB_DECK_ALIASES = {'environment-nature': 'environment', 'education-learning': 'education', 'travel-transport': 'travel', 'technology-internet': 'technology', 'work-career-money': 'work', 'food-health': 'health'};
const canonicalDeck = id => {
  const match = /^eng\.vocabulary:(.+)$/.exec(String(id || ''));
  return match && VOCAB_DECK_ALIASES[match[1]] ? `eng.vocabulary:${VOCAB_DECK_ALIASES[match[1]]}` : id;
};
function allFlashcards() {
  const facts = (getContent().cards || []).filter(card => !((isPilotRequested() || getState().pilot?.enabled) && card.subject !== 'math')).flatMap(card => {
    const forward = {...card, flashId: card.id, familyId: card.id, deckId: canonicalDeck(card.deckId || card.topic), front: card.front, back: card.back};
    if (!card.id.startsWith('eng-vocab-')) return [forward];
    return [forward, {...card, id: `reverse:${card.id}`, flashId: `reverse:${card.id}`, familyId: card.id, deckId: 'eng.vocabulary:reverse', front: card.back, back: card.front, reverse: true}];
  });
  const questions = questionFlashcards(allQuestions(), getState().cardSchedule);
  return [...facts, ...questions];
}
// Ukrainian titles for English vocabulary decks (topic slug → title).
const VOCAB_DECK_TITLES = {
  society: 'Суспільство', science: 'Наука', context: 'Слова в контексті',
  'family-relationships': 'Сім’я і стосунки', 'education-learning': 'Освіта й навчання', 'work-career-money': 'Робота, кар’єра, гроші',
  'travel-transport': 'Подорожі й транспорт', 'food-health': 'Їжа і здоров’я', 'technology-internet': 'Технології та інтернет',
  'environment-nature': 'Довкілля і природа', 'housing-city-life': 'Житло і життя в місті', 'shopping-services': 'Покупки й послуги',
  'culture-arts-media': 'Культура, мистецтво, медіа', 'sport-science-society': 'Спорт, наука, суспільство',
  'emotions-character-psychology': 'Емоції та характер', 'communication-language': 'Спілкування і мова',
  'weather-seasons-disasters': 'Погода, пори року, стихії', 'hobbies-games-free-time': 'Хобі та вільний час',
  'fashion-clothes-appearance': 'Одяг і зовнішність', 'crime-law-safety': 'Право і безпека', 'history-time-change': 'Історія і час',
  'geography-countries': 'Географія і країни', 'home-cooking-dining-out': 'Дім, кухня, ресторани',
  'business-industry-innovation': 'Бізнес та інновації', 'phrasal-verbs-idiomatic-expressions-b1': 'Фразові дієслова й ідіоми (B1)',
  'academic-linking-vocabulary-b1': 'Слова-зв’язки (B1)', 'daily-routine-lifestyle': 'Щоденне життя', daily: 'Щоденне життя', education: 'Освіта й навчання', travel: 'Подорожі й транспорт', technology: 'Технології та інтернет', work: 'Робота, кар’єра, гроші', health: 'Їжа і здоров’я', environment: 'Довкілля і природа',
};

function renderCards() {
  refreshVocabStats();
  const cards = allFlashcards();
  const deck = $('#card-deck');
  if (!deck) return;
  const keys = [...new Set(cards.map(c => c.deckId).filter(Boolean))];
  const previous = deck.value;
  const vocabTitle = topic => VOCAB_DECK_TITLES[topic] || topic.replace(/[-_]+/g, ' ');
  const titleOf = id => {
    if (id === 'eng.vocabulary:reverse') return 'Українська → англійська';
    if (id.startsWith('eng.vocabulary:')) return vocabTitle(id.split(':')[1]);
    const external = id.match(/^gemini\.(\w+):(.+)$/);
    if (external) return external[2];
    return topicById(id)?.title || id;
  };
  // Decks are grouped by subject so the list of ~60 decks stays scannable.
  const groupOf = id => id.startsWith('eng.vocabulary:') ? 'english-vocab' : (id.match(/^gemini\.(\w+):/)?.[1] || topicById(id)?.subjectId || 'other');
  const GROUPS = [['math', 'Математика'], ['ukrainian', 'Українська мова'], ['history', 'Історія України'], ['english', 'Англійська мова'], ['english-vocab', 'Англійська · лексика'], ['other', 'Інше']];
  const options = id => `<option value="${escapeHTML(id)}">${escapeHTML(titleOf(id))}</option>`;
  deck.innerHTML = `<option value="all">Усі колоди</option>` + GROUPS.map(([group, label]) => {
    const ids = keys.filter(id => groupOf(id) === group).sort((a, b) => titleOf(a).localeCompare(titleOf(b), 'uk'));
    return ids.length ? `<optgroup label="${escapeHTML(label)}">${ids.map(options).join('')}</optgroup>` : '';
  }).join('');
  const vocab = (getContent().cards || []).filter(card => card.vocabWord);
  const learned = vocab.filter(card => Number(getState().cardSchedule?.[card.id]?.box || 0) >= 4 || getState().vocabMastery?.[canonicalVocabKey(card.id)]?.status === 'known').length;
  const progress = $('#vocab-progress');
  if (progress) progress.textContent = getContent().englishVocabulary?.loaded
    ? (() => { const target = Number(getContent().englishVocabulary.targetCount) || 0; const size = vocab.length >= target ? `У словнику ${countUk(vocab.length, FORMS.word)}` : `У словнику ${vocab.length} із ${target} слів`; return `${size}; вивчено ${learned}.`; })()
    : 'Словник із 5000 слів завантажиться під час відкриття карток.';
  if ([...deck.options].some(o => o.value === previous)) deck.value = previous;
  $('#card-new-limit').value = String(getState().cardNewLimit);
  $('#card-new-limit').setAttribute('aria-description', getState().cardNewLimit === 0 ? 'Нові картки вимкнено; доступні лише повторення.' : `Щоденний ліміт нових карток: ${getState().cardNewLimit}.`);
  startScheduledCards();
  renderDailyChallenge();
}
function renderDailyChallenge() {
  const panel = $('#daily-challenge');
  if (!panel) return;
  panel.hidden = Boolean(getState().pilot?.enabled);
  if (panel.hidden) return;
  const key = localDayKey();
  const today = getState().dailyChallenge?.date === key ? getState().dailyChallenge : null;
  $('#start-daily-challenge').textContent = today?.complete ? `Виконано · ${today.score}/5` : today?.started ? 'Продовжити виклик' : 'Почати виклик';
}
// Games respect the chosen deck (falling back to all cards when it is too small).
function gameCards(min = 4) {
  const selected = $('#card-deck')?.value || 'all';
  const all = allFlashcards();
  const families = new Set(all.filter(card => card.deckId === selected).map(card => card.familyId));
  const chosen = selected === 'all' ? all : all.filter(card => families.has(card.familyId));
  return chosen.length >= min ? chosen : all;
}
// The prompt side of a card must not contain its own answer (e.g. an example sentence).
const promptFace = text => String(text ?? '').split('\n')[0].replace(/\s*Приклад:.*$/su, '').trim();
const ROUND = 10;
function stopCardGame() { if (gameTimer) clearInterval(gameTimer); gameTimer = null; }
async function startPairGame() {
  stopCardGame();
  const {pairMatchScore} = await loadCardGames();
  const area = $('#card-game-area');
  const grouped = new Map(); gameCards(12).forEach(card => { const rows=grouped.get(card.familyId)||[]; rows.push(card); grouped.set(card.familyId,rows); });
  const families=[...grouped.values()].filter(rows=>rows.length>1).sort(()=>Math.random()-.5).slice(0,6);
  const cards = families.flatMap(rows=>rows.slice(0,2));
  if (cards.length < 12) { area.textContent = 'Для гри поки недостатньо шести пар карток. Для англійських слів є картки у двох напрямах.'; return; }
  const deck = cards.map(c => ({...c, face: c.front})).sort(() => Math.random() - .5);
  const open = new Set(); let matched = new Set(); let moves = 0; const started = Date.now();
  const paint = () => { area.innerHTML = `<p>Пари: ${matched.size / 2}/6 · Ходи: ${moves} <span id="pair-status" aria-live="polite"></span></p><div class="pair-board">${deck.map((c,i) => `<button class="pair-card" data-pair="${i}" aria-pressed="${open.has(c.flashId) || matched.has(c.flashId)}">${open.has(c.flashId) || matched.has(c.flashId) ? escapeHTML(promptFace(c.front)) : 'Показати картку'}</button>`).join('')}</div>`; area.querySelectorAll('[data-pair]').forEach(btn => btn.addEventListener('click', () => {
    const card = deck[Number(btn.dataset.pair)]; if (matched.has(card.flashId) || open.has(card.flashId) || open.size >= 2) return;
    open.add(card.flashId); if (open.size === 2) { moves++; const ids = [...open]; if (pairMatchScore(deck, ids)) { ids.forEach(id => matched.add(id)); open.clear(); if (matched.size === 12) { const seconds = Math.ceil((Date.now()-started)/1000); getState().cardGameBest.pairs = Math.min(getState().cardGameBest.pairs || Infinity, seconds); if (!Number.isFinite(getState().cardGameBest.pairs)) getState().cardGameBest.pairs = seconds; saveState(); area.innerHTML = `<p role="status">Усі пари знайдено за ${seconds} с і ${moves} ходів. Найкращий час: ${getState().cardGameBest.pairs} с.</p>`; return; } } else setTimeout(() => { open.clear(); paint(); }, 700); }
    paint();
  })); };
  paint();
}
async function startLightningGame() {
  stopCardGame();
  const {dailyChallengeCards} = await loadCardGames();
  const pool = dailyChallengeCards(gameCards(), String(Date.now()), 40);
  if (!pool.length) return;
  let index = 0, known = 0, unknown = 0, remaining = 60;
  const area = $('#card-game-area');
  const paint = () => {
    const card = pool[index % pool.length];
    area.innerHTML = `<p><b>${remaining} с</b> · знаю ${known} · повторити ${unknown}</p><article class="study-card"><h3>${escapeHTML(promptFace(card.front))}</h3><p id="lightning-answer" hidden>${escapeHTML(card.back)}</p></article><div class="card-actions"><button id="lightning-reveal" class="primary-button">Показати відповідь</button><button class="primary-button" data-lightning="known" hidden>Знаю</button><button class="subtle-button" data-lightning="unknown" hidden>Не знаю · повторити</button></div>`;
    $('#lightning-reveal').addEventListener('click', () => { $('#lightning-answer').hidden = false; $('#lightning-reveal').hidden = true; area.querySelectorAll('[data-lightning]').forEach(btn => { btn.hidden = false; }); });
    area.querySelectorAll('[data-lightning]').forEach(btn => btn.addEventListener('click', () => { const rating = btn.dataset.lightning; if (card.vocabWord) { getState().vocabMastery ||= {}; recordVocabOutcome(getState().vocabMastery, card.familyId || card.id, rating === 'known' ? 'known' : 'unknown'); } if (rating === 'known') known++; else { unknown++; getState().cardSchedule = reviewLeitner(getState().cardSchedule, card.flashId, 'unknown'); } saveState(); refreshVocabStats(); index++; if (index >= pool.length) index = 0; paint(); }));
  };
  paint(); gameTimer = setInterval(() => { remaining--; if (remaining <= 0) { stopCardGame(); area.innerHTML = `<p role="status">Час! Знаю: ${known}, повторити: ${unknown}. Помилки не додані до журналу оцінювання.</p>`; } else { const counter = area.querySelector('p'); if (counter) counter.innerHTML = `<b>${remaining} с</b> · знаю ${known} · повторити ${unknown}`; } }, 1000);
}
function ensureVocabMasteryMap() {
  getState().vocabMastery ||= {};
  return getState().vocabMastery;
}
function refreshVocabStats() {
  const statsEl = $('#vocab-quiz-stats');
  if (!statsEl) return;
  const summary = summarizeVocabMastery(allFlashcards(), ensureVocabMasteryMap());
  statsEl.innerHTML = `Усі слова: <b>${summary.total}</b> · <span class="vocab-stat-known">Знаю: <b>${summary.knownCount}</b></span> · <span class="vocab-stat-unknown">Не знаю: <b>${summary.unknownCount}</b></span>`;
}
async function startTypedGame(opts = {}) {
  stopCardGame();
  const {deterministicSample, checkTypedAnswer} = await loadCardGames();
  const isCustomOpts = opts && typeof opts === 'object' && !('target' in opts) && !('currentTarget' in opts);
  const custom = isCustomOpts ? opts : {};
  const area = custom.areaEl || $('#card-game-area');
  const dir = custom.dir || $('#vocab-quiz-dir')?.value || 'en-ua';
  const lvl = custom.lvl || $('#vocab-quiz-level')?.value || 'all';
  const listFilter = custom.listFilter || $('#vocab-quiz-list')?.value || 'all';
  const masteryMap = ensureVocabMasteryMap();

  const fullDeck = allFlashcards();
  const vocabOnly = fullDeck.filter(c => c.vocabWord);
  const sourcePool = vocabOnly.length ? vocabOnly : gameCards();

  let basePool = sourcePool.filter(c => {
    if (vocabOnly.length) {
      if (dir === 'en-ua' && c.reverse) return false;
      if (dir === 'ua-en' && !c.reverse) return false;
    }
    const status = masteryMap[canonicalVocabKey(c.familyId || c.id)]?.status || 'unseen';
    if (listFilter === 'unknown' && status !== 'unknown') return false;
    if (listFilter === 'known' && status !== 'known') return false;
    if (listFilter === 'unseen' && status !== 'unseen') return false;
    if (lvl === 'travel') return c.vocabTopic === 'travel';
    if (lvl !== 'all') {
      if (lvl === 'A2') return c.vocabLevel === 'A1' || c.vocabLevel === 'A2';
      return c.vocabLevel === lvl;
    }
    return true;
  });
  if (!basePool.length && listFilter === 'unknown') {
    area.innerHTML = `<p role="status">У списку «Не знаю» поки порожньо для обраного фільтра. Натискай «Не знаю» під час квізу — слова з’являться тут для повторення.</p>`;
    return;
  }
  if (!basePool.length) basePool = sourcePool.filter(c => (dir === 'ua-en' ? c.reverse : (dir === 'en-ua' ? !c.reverse : true)));
  if (!basePool.length) basePool = sourcePool;
  const seenCount = Number(getState().vocabSeenCount) || 0;
  let pool;
  if (listFilter === 'unknown') {
    pool = deterministicSample(basePool, Date.now(), Math.min(ROUND, basePool.length));
  } else {
    const dueUnknown = basePool.filter(c => {
      const e = masteryMap[canonicalVocabKey(c.familyId || c.id)];
      return e?.status === 'unknown' && (e.dueAfter || 0) <= seenCount;
    });
    const nonWaiting = basePool.filter(c => {
      const e = masteryMap[canonicalVocabKey(c.familyId || c.id)];
      return !(e?.status === 'unknown' && (e.dueAfter || 0) > seenCount);
    });
    const pickedDue = deterministicSample(dueUnknown, Date.now(), Math.min(4, dueUnknown.length));
    const dueIds = new Set(pickedDue.map(c => c.id));
    const restPool = (nonWaiting.length ? nonWaiting : basePool).filter(c => !dueIds.has(c.id));
    const pickedRest = deterministicSample(restPool, Date.now() + 1, Math.max(0, Math.min(ROUND - pickedDue.length, restPool.length)));
    pool = deterministicSample([...pickedDue, ...pickedRest], Date.now() + 2, pickedDue.length + pickedRest.length);
  }
  let index = 0, correct = 0, streak = 0, checked = false, hintUsed = false, copyMode = false;

  const paint = () => {
    checked = false;
    hintUsed = false;
    copyMode = false;
    refreshVocabStats();
    custom.onMasteryChange?.();
    if (index >= pool.length) {
      const s = summarizeVocabMastery(allFlashcards(), ensureVocabMasteryMap());
      area.innerHTML = `<p role="status">Раунд завершено: <b>${correct} із ${pool.length}</b>. У списку «Знаю»: <b>${s.knownCount}</b>, «Не знаю»: <b>${s.unknownCount}</b>.</p><div class="card-actions"><button class="primary-button" id="typed-again">Ще раунд (${Math.min(ROUND, basePool.length)} слів)</button>${s.unknownCount > 0 && listFilter !== 'unknown' ? '<button class="subtle-button" id="typed-practice-unknown">Повторити «Не знаю»</button>' : ''}</div>`;
      area.querySelector('#typed-again')?.addEventListener('click', () => startTypedGame(custom));
      area.querySelector('#typed-practice-unknown')?.addEventListener('click', () => startTypedGame({...custom, listFilter: 'unknown'}));
      return;
    }
    const card = pool[index];
    const wordKey = canonicalVocabKey(card.familyId || card.id);
    const wordEntry = masteryMap[wordKey];
    const expected = String(card.back).split('\n')[0];
    const enPhrase = card.reverse ? expected.split(/[;,]/)[0].trim() : String(card.front || '').split('\n')[0].trim();
    const enVoice = typeof speechSynthesis !== 'undefined' ? speechSynthesis.getVoices().find(v => /^en([_-]|$)/i.test(v.lang || '')) : null;
    const lvlBadge = card.vocabLevel ? `<span class="badge">${escapeHTML(card.vocabLevel)}</span>` : '';
    const topicBadge = card.vocabTopic ? `<span class="muted">${escapeHTML(VOCAB_DECK_TITLES[card.vocabTopic] || card.vocabTopic)}</span>` : '';
    const statusBadge = wordEntry?.status === 'unknown'
      ? `<span class="badge vocab-badge-unknown">Не знаю · ${wordEntry.streak || 0}/2</span>`
      : wordEntry?.status === 'known'
        ? `<span class="badge vocab-badge-known">Знаю</span>`
        : '';
    area.innerHTML = `
      <p>Слово ${index + 1}/${pool.length} · правильно <b>${correct}</b> · серія <b>${streak}</b> ${lvlBadge} ${statusBadge} ${topicBadge}</p>
      <article class="study-card"><h3>${escapeHTML(promptFace(card.front))}</h3></article>
      <label class="response-field">Напиши переклад
        <input id="typed-card-answer" autocomplete="off" placeholder="Введи переклад і натисни Enter…">
      </label>
      <div class="card-actions">
        <button class="primary-button" id="typed-check">Перевірити</button>
        <button class="subtle-button" id="typed-unknown" type="button">Не знаю</button>
        <button class="subtle-button" id="typed-hint" type="button">Підказка</button>
        ${enVoice ? '<button class="subtle-button" id="typed-speak" type="button">🔊 Озвучити</button>' : ''}
        <button class="subtle-button" id="typed-next" hidden>Далі →</button>
      </div>
      <p id="typed-feedback" aria-live="polite"></p>`;
    if (enVoice) {
      area.querySelector('#typed-speak')?.addEventListener('click', () => {
        const u = new SpeechSynthesisUtterance(enPhrase);
        u.voice = enVoice;
        u.lang = enVoice.lang;
        speechSynthesis.cancel();
        speechSynthesis.speak(u);
      });
    }
    const input = area.querySelector('#typed-card-answer');
    const feedbackEl = area.querySelector('#typed-feedback');
    const nextBtn = area.querySelector('#typed-next');
    const checkBtn = area.querySelector('#typed-check');
    const unknownBtn = area.querySelector('#typed-unknown');
    const hintBtn = area.querySelector('#typed-hint');
    const lockControls = () => {
      nextBtn.hidden = false;
      checkBtn.disabled = true;
      unknownBtn.disabled = true;
      hintBtn.disabled = true;
    };
    input.addEventListener('keydown', event => {
      if (event.key === 'Enter') {
        event.preventDefault();
        if (copyMode || !checked) checkBtn.click();
        else nextBtn.click();
      }
    });
    input.focus();
    hintBtn.addEventListener('click', () => {
      if (checked || copyMode || hintUsed) return;
      hintUsed = true;
      const first = expected.split(/[;,]/)[0].trim();
      feedbackEl.textContent = `Підказка: починається на «${first.slice(0, 2)}…» (${first.length} симв.)`;
      input.focus();
    });
    unknownBtn.addEventListener('click', () => {
      if (checked || copyMode) return;
      copyMode = true;
      streak = 0;
      getState().vocabSeenCount = (Number(getState().vocabSeenCount) || 0) + 1;
      recordVocabOutcome(ensureVocabMasteryMap(), wordKey, 'unknown', Date.now(), getState().vocabSeenCount);
      getState().cardSchedule = reviewLeitner(getState().cardSchedule, card.flashId, 'unknown');
      saveState();
      refreshVocabStats();
      custom.onMasteryChange?.();
      const ex = card.example_sentence ? ` · Приклад: ${card.example_sentence}${card.example_ua ? ' (' + card.example_ua + ')' : ''}` : '';
      const firstExpected = expected.split(/[;,]/)[0].trim();
      feedbackEl.textContent = `Переклад: ${expected}${ex} · Напиши це слово 1 раз для закріплення і рушаймо далі (повернеться через 50–100 слів).`;
      input.value = '';
      input.placeholder = `Введи «${firstExpected}» і натисни Enter…`;
      checkBtn.textContent = 'Закріпити і далі →';
      unknownBtn.disabled = true;
      hintBtn.disabled = true;
      nextBtn.textContent = 'Пропустити →';
      nextBtn.hidden = false;
      input.focus();
    });
    checkBtn.addEventListener('click', () => {
      if (copyMode) {
        const res = checkTypedAnswer(expected, input.value);
        if (res.ok) {
          index++;
          paint();
        } else {
          const firstExpected = expected.split(/[;,]/)[0].trim();
          feedbackEl.textContent = `Введи переклад «${firstExpected}» без помилок (або натисни «Пропустити →»).`;
          input.focus();
        }
        return;
      }
      if (checked) return;
      checked = true;
      getState().vocabSeenCount = (Number(getState().vocabSeenCount) || 0) + 1;
      const res = checkTypedAnswer(expected, input.value);
      const ex = card.example_sentence ? ` · Приклад: ${card.example_sentence}${card.example_ua ? ' (' + card.example_ua + ')' : ''}` : '';
      if (res.ok) {
        correct++;
        streak++;
        const outcome = recordVocabOutcome(ensureVocabMasteryMap(), wordKey, 'known', Date.now(), getState().vocabSeenCount);
        getState().cardSchedule = reviewLeitner(getState().cardSchedule, card.flashId, 'known');
        if (outcome.graduated) {
          feedbackEl.textContent = `✓ Точно! (2/2 — перенесено з «Не знаю» до «Знаю»!) ${expected}${ex}`;
        } else if (outcome.status === 'unknown') {
          feedbackEl.textContent = `✓ Точно! (${outcome.streak}/2 — повернеться через 50–100 слів; ще 1 правильна відповідь і перейде в «Знаю») ${expected}${ex}`;
        } else {
          feedbackEl.textContent = `✓ Точно! ${expected}${ex}`;
        }
      } else {
        streak = 0;
        recordVocabOutcome(ensureVocabMasteryMap(), wordKey, 'unknown', Date.now(), getState().vocabSeenCount);
        getState().cardSchedule = reviewLeitner(getState().cardSchedule, card.flashId, res.close ? 'hard' : 'unknown');
        feedbackEl.textContent = res.close
          ? `≈ Майже (описка)! Правильно: ${expected}${ex} · Додано до «Не знаю» (повернеться через 50–100 слів)`
          : `✗ Правильно: ${expected}${ex} · Додано до «Не знаю» (повернеться через 50–100 слів)`;
      }
      saveState();
      refreshVocabStats();
      custom.onMasteryChange?.();
      lockControls();
    });
    nextBtn.addEventListener('click', () => { index++; paint(); });
  };
  if (pool.length) paint(); else area.textContent = 'Карток поки немає.';
}
async function startClozeGame() {
  stopCardGame();
  const {buildVocabCloze, deterministicSample} = await loadCardGames();
  const words = gameCards().filter(card => card.vocabWord && !card.reverse && card.example_sentence);
  if (words.length < 4) { $('#card-game-area').textContent = 'Для цього режиму поки потрібно щонайменше чотири словникові картки з прикладами.'; return; }
  const pool = deterministicSample(words, Date.now(), Math.min(words.length, ROUND * 3));
  let index = 0, correct = 0, skipped = 0, asked = 0;
  const area = $('#card-game-area');
  const paint = () => {
    const card = pool[index % pool.length];
    const cloze = buildVocabCloze(card, words, `${card.id}:${index}`);
    if (!cloze) {
      // Skip words that cannot form a fair question instead of stopping the round.
      if (++skipped >= pool.length) { area.textContent = 'Для цих слів поки немає однозначних варіантів у реченнях.'; return; }
      index++;
      if (index >= pool.length) { area.innerHTML = `<p role="status">Раунд завершено: правильних відповідей ${correct}. Ця вправа не змінює оцінку тем.</p>`; return; }
      paint(); return;
    }
    skipped = 0; asked++;
    area.innerHTML = `<p>Слово в реченні · ${asked}/${Math.min(ROUND, pool.length)}</p><article class="study-card"><h3>${escapeHTML(cloze.sentence)}</h3></article><div class="quiz-actions">${cloze.options.map(option => `<button class="subtle-button" data-cloze="${escapeHTML(option)}">${escapeHTML(option)}</button>`).join('')}</div><p id="cloze-feedback" role="status" aria-live="polite"></p><button class="primary-button" id="cloze-next" hidden>Далі</button>`;
    area.querySelectorAll('[data-cloze]').forEach(button => button.addEventListener('click', () => {
      if (area.querySelector('[data-cloze][disabled]')) return;
      const ok = button.dataset.cloze === cloze.answer;
      if (ok) correct++;
      recordVocabOutcome(ensureVocabMasteryMap(), card.familyId || card.id, ok ? 'known' : 'unknown');
      saveState();
      refreshVocabStats();
      area.querySelectorAll('[data-cloze]').forEach(option => { option.disabled = true; if (option.dataset.cloze === cloze.answer) option.classList.add('answer-correct'); });
      $('#cloze-feedback').textContent = ok ? `Так. ${card.front} — ${card.back}` : `Правильне слово: ${card.front} — ${card.back}`;
      $('#cloze-next').hidden = false;
    }));
    $('#cloze-next').addEventListener('click', () => {
      index++;
      if (index >= pool.length || asked >= ROUND) area.innerHTML = `<p role="status">Раунд завершено: правильних відповідей ${correct} із ${asked}. Ця вправа не змінює оцінку тем.</p>`;
      else paint();
    });
  };
  paint();
}
async function startDailyChallenge() {
  if (getState().pilot?.enabled) return;
  const {dailyChallengeCards} = await loadCardGames();
  const key=localDayKey(); let challenge=getState().dailyChallenge?.date===key ? getState().dailyChallenge : {date:key, started:true, index:0, score:0, complete:false};
  const cards=dailyChallengeCards(allFlashcards(), `${key}:bkt_graph`, 5); if(cards.length<5) { showToast('Для щоденного виклику поки недостатньо карток.'); return; }
  getState().dailyChallenge=challenge; saveState(); const area=$('#daily-challenge-area');
  const paint=()=>{ renderDailyChallenge(); if(challenge.complete){ area.innerHTML=`<p role="status">Результат: ${challenge.score}/5</p><button class="subtle-button" id="share-daily-result">Копіювати результат</button>`; $('#share-daily-result').addEventListener('click', async()=>{ const text=`AXON · ${key} · ${challenge.score}/5`; try { await navigator.clipboard.writeText(text); showToast('Скопійовано лише результат.'); } catch { showToast(text); } }); return; }
    const card=cards[challenge.index]; area.innerHTML=`<p>Картка ${challenge.index+1}/5</p><article class="study-card"><h3>${escapeHTML(card.front)}</h3><div id="challenge-answer" hidden>${escapeHTML(card.back)}</div></article><div class="card-actions"><button id="challenge-reveal" class="primary-button">Показати</button><button id="challenge-yes" class="subtle-button" hidden>Знав</button><button id="challenge-no" class="subtle-button" hidden>Повторити</button></div>`;
    $('#challenge-reveal').addEventListener('click',()=>{ $('#challenge-answer').hidden=false; $('#challenge-yes').hidden=false; $('#challenge-no').hidden=false; $('#challenge-reveal').hidden=true; });
    const answer=known=>{ if(known) challenge.score++; else getState().cardSchedule=reviewLeitner(getState().cardSchedule,card.flashId,'unknown'); challenge.index++; if(challenge.index>=5) challenge.complete=true; getState().dailyChallenge=challenge; saveState(); paint(); };
    $('#challenge-yes').addEventListener('click',()=>answer(true)); $('#challenge-no').addEventListener('click',()=>answer(false));
  }; paint();
}
function paintScheduledCard() {
  $('#cards-due-count').textContent = `${activeCards.length} у черзі`;
  $('#cards-review-count').textContent = `Повторень: ${activeSessionReviewCount}`;
  const seen = getState().newCardsSeen[localDayKey()] || [];
  $('#cards-new-count').textContent = `Нових сьогодні: ${seen.length}/${getState().cardNewLimit}`;
  const topic = activeCard?.reverse ? 'Англійська · зворотний напрям' : topicById(activeCard?.topic)?.title || 'Картка';
  $('#card-topic').textContent = activeCard ? topic : '';
  $('#card-front').textContent = activeCard?.front || (allFlashcards().length ? 'На сьогоднішню сесію карток більше немає. Повторення повернуться у свій день.' : 'Карток поки немає.');
  $('#card-back').hidden = true;
  const backText = activeCard?.back || '';
  const example = activeCard?.example_sentence;
  // One block wrapper: the face is a grid, so bare text and rendered formulas
  // would each become a separate row (a formula per line, spilling out of the card).
  const backBody = document.createElement('div');
  backBody.className = 'card-back-text';
  backBody.textContent = example ? `${backText}\n\nПриклад: ${example}` : backText;
  $('#card-back').replaceChildren(backBody);
  $('#study-card').classList.remove('flipped');
  $('#reveal-card').hidden = !activeCard;
  const speakButton = $('#speak-card');
  const englishVoiceAvailable = typeof speechSynthesis !== 'undefined' && speechSynthesis.getVoices().some(voice => /^en([_-]|$)/i.test(voice.lang || ''));
  speakButton.hidden = !activeCard || !activeCard.vocabWord || !englishVoiceAvailable || activeCard.reverse;
  $$('[data-card-rating]').forEach(b => { b.hidden = true; });
  const summary = $('#card-session-summary');
  if (!activeCard && activeCardSessionStats.rated) {
    summary.hidden = false;
    summary.textContent = `Сесію завершено: ${activeCardSessionStats.rated} ${pluralUk(activeCardSessionStats.rated, ['оцінена картка', 'оцінені картки', 'оцінених карток'])}; знаю — ${activeCardSessionStats.known}, важко — ${activeCardSessionStats.hard}, повторити — ${activeCardSessionStats.unknown}.`;
    if (!activeCardSessionFinalized) { activeCardSessionFinalized = true; getState().sessions = Math.max(0, Number(getState().sessions) || 0) + 1; saveState(); }
  } else summary.hidden = true;
  if (activeCard) activeCardStartedAt = Date.now();
}
function startScheduledCards() {
  const selectedDeck = $('#card-deck').value;
  const cards = allFlashcards().filter(c => selectedDeck === 'all' || c.deckId === selectedDeck);
  const day = localDayKey();
  const seen = getState().newCardsSeen[day] || [];
  const session = selectCardSession(cards, getState().cardSchedule, seen, getState().cardNewLimit);
  activeCards = session.cards;
  activeNewIds = new Set(session.newIds);
  activeReviewIds = new Set(session.reviewIds);
  activeSessionReviewCount = session.reviewIds.length;
  activeCard = activeCards[0] || null;
  activeCardSessionStats = {rated: 0, unknown: 0, hard: 0, known: 0};
  activeCardSessionFinalized = false;
  paintScheduledCard();
}
function revealScheduledCard() {
  if (!activeCard) return;
  $('#card-back').hidden = false;
  $('#study-card').classList.add('flipped');
  $('#reveal-card').hidden = true;
  updateSpeakButton();
  $$('[data-card-rating]').forEach(b => { b.hidden = false; });
}
function flipScheduledCard() {
  if (!activeCard) return;
  if ($('#card-back').hidden) revealScheduledCard();
  else {
    $('#card-back').hidden = true;
    $('#study-card').classList.remove('flipped');
    $('#reveal-card').hidden = false;
    $$('[data-card-rating]').forEach(button => { button.hidden = true; });
  }
  updateSpeakButton();
}
function updateSpeakButton() {
  const button = $('#speak-card');
  const voiceAvailable = typeof speechSynthesis !== 'undefined' && speechSynthesis.getVoices().some(voice => /^en([_-]|$)/i.test(voice.lang || ''));
  button.hidden = !activeCard?.vocabWord || activeCard.reverse || !voiceAvailable;
}
function rateScheduledCard(rating) {
  if (!activeCard) return;
  const current = activeCard;
  const elapsedSeconds = Math.max(1, Math.round((Date.now() - (activeCardStartedAt || Date.now())) / 1000));
  activeCardSessionStats.rated++;
  activeCardSessionStats[rating]++;
  getState().studyEvents = Array.isArray(getState().studyEvents) ? getState().studyEvents : [];
  getState().studyEvents.push({timestamp: Date.now(), seconds: elapsedSeconds, kind: 'flashcard', cardId: current.flashId});
  if (getState().studyEvents.length > 5000) getState().studyEvents = getState().studyEvents.slice(-5000);
  getState().totalSeconds = Math.min(Number.MAX_SAFE_INTEGER, (Number(getState().totalSeconds) || 0) + countedSeconds(elapsedSeconds));
  getState().minutes = Math.floor(getState().totalSeconds / 60);
  const wasNew = activeNewIds.has(current.flashId);
  if (wasNew) {
    const day = localDayKey();
    const seen = getState().newCardsSeen[day] || [];
    getState().newCardsSeen[day] = [...new Set([...seen, current.flashId])].slice(0, 100);
  }
  getState().cardSchedule = reviewLeitner(getState().cardSchedule, current.flashId, rating);
  activeCards = advanceCardQueue(activeCards, current, rating);
  activeNewIds.delete(current.flashId);
  if (activeReviewIds.delete(current.flashId)) activeSessionReviewCount = Math.max(0, activeSessionReviewCount - 1);
  activeCard = activeCards[0] || null;
  saveState();
  paintScheduledCard();
}
function speakScheduledEnglishCard() {
  if (!activeCard || typeof speechSynthesis === 'undefined') return;
  const voice = speechSynthesis.getVoices().find(item => /^en([_-]|$)/i.test(item.lang || ''));
  if (!voice) return;
  const phrase = activeCard.reverse ? activeCard.back : activeCard.front;
  const utterance = new SpeechSynthesisUtterance(String(phrase || '').split('\n')[0]);
  utterance.voice = voice;
  utterance.lang = voice.lang;
  speechSynthesis.cancel();
  speechSynthesis.speak(utterance);
}

  function setSearchCard(card) {
    activeCards = card ? [card] : [];
    activeCard = card || null;
    activeNewIds = new Set(); activeReviewIds = new Set(); activeSessionReviewCount = 0;
    activeCardSessionStats = {rated: 0, unknown: 0, hard: 0, known: 0};
    activeCardSessionFinalized = false;
    paintScheduledCard();
  }
  function selectSubjectDeck(subjectId) {
    const subject = getContent().subjects.find(row => row.id === subjectId);
    const deck = $('#card-deck');
    if (!subject || !deck) return false;
    const topicIds = new Set(subject.topics.map(topic => topic.id));
    const option = [...deck.options].find(item => topicIds.has(item.value));
    if (!option) return false;
    deck.value = option.value;
    deck.dispatchEvent(new Event('change', {bubbles: true}));
    return true;
  }
  function clearActiveCard() { activeCard = null; }
  return {allFlashcards, renderCards, renderDailyChallenge, stopCardGame, startPairGame, startLightningGame, startTypedGame, startClozeGame, startDailyChallenge,
    revealScheduledCard, flipScheduledCard, rateScheduledCard, speakScheduledEnglishCard, getActiveCard: () => activeCard, setSearchCard, selectSubjectDeck, clearActiveCard, refreshVocabStats, vocabDeckTitles: VOCAB_DECK_TITLES};
}
