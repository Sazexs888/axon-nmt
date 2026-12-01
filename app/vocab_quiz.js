import {reviewLeitner} from './model.js';
import {canonicalVocabKey, recordVocabOutcome, summarizeVocabMastery} from './vocab_mastery.js';

const promptFace = text => String(text ?? '').split('\n')[0].replace(/\s*Приклад:.*$/su, '').trim();

export async function runTypedVocabQuiz({
  $, escapeHTML, getState, saveState, allFlashcards, gameCards, loadCardGames,
  vocabDeckTitles, refreshVocabStats, opts = {},
}) {
  const {checkTypedAnswer} = await loadCardGames();
  const isCustomOpts = opts && typeof opts === 'object' && !('target' in opts) && !('currentTarget' in opts);
  const custom = isCustomOpts ? opts : {};
  const area = custom.areaEl || $('#card-game-area');
  const dir = custom.dir || $('#vocab-quiz-dir')?.value || 'en-ua';
  const lvl = custom.lvl || $('#vocab-quiz-level')?.value || 'all';
  const topic = custom.topic || 'all';
  const listFilter = custom.listFilter || $('#vocab-quiz-list')?.value || 'all';
  getState().vocabMastery ||= {};

  const fullDeck = allFlashcards();
  const vocabOnly = fullDeck.filter(c => c.vocabWord);
  const sourcePool = vocabOnly.length ? vocabOnly : gameCards();

  const matchesLevelAndDir = c => {
    if (vocabOnly.length) {
      if (dir === 'en-ua' && c.reverse) return false;
      if (dir === 'ua-en' && !c.reverse) return false;
    }
    if (topic !== 'all' && c.vocabTopic !== topic) return false;
    if (lvl === 'travel') return c.vocabTopic === 'travel';
    if (lvl !== 'all') {
      if (lvl === 'A2') return c.vocabLevel === 'A1' || c.vocabLevel === 'A2';
      return c.vocabLevel === lvl;
    }
    return true;
  };

  let askedCount = 0;
  let correct = 0;
  let streak = 0;
  let lastWordKey = '';
  const sessionSeen = new Set();

  const getAvailablePool = () => {
    const masteryMap = getState().vocabMastery || {};
    let candidates = sourcePool.filter(matchesLevelAndDir);
    if (!candidates.length) candidates = sourcePool.filter(c => (dir === 'ua-en' ? c.reverse : (dir === 'en-ua' ? !c.reverse : true)));
    if (!candidates.length) candidates = sourcePool;

    return candidates.filter(c => {
      const status = masteryMap[canonicalVocabKey(c.familyId || c.id)]?.status || 'unseen';
      if (listFilter === 'unknown') return status === 'unknown';
      if (listFilter === 'known') return status === 'known';
      if (listFilter === 'unseen') return status === 'unseen';
      // Default 'all' mode: never repeat words already marked as 'known'.
      return status !== 'known';
    });
  };

  const pickNextCard = () => {
    const masteryMap = getState().vocabMastery || {};
    const seenCount = Number(getState().vocabSeenCount) || 0;
    const pool = getAvailablePool();
    if (!pool.length) return {card: null, remainingCount: 0};

    if (listFilter === 'all') {
      const dueUnknown = pool.filter(c => {
        const key = canonicalVocabKey(c.familyId || c.id);
        const e = masteryMap[key];
        return e?.status === 'unknown' && (e.dueAfter || 0) <= seenCount && key !== lastWordKey;
      });
      if (dueUnknown.length) {
        const card = dueUnknown[Math.floor(Math.random() * dueUnknown.length)];
        return {card, remainingCount: pool.length};
      }
    }

    const nonWaiting = pool.filter(c => {
      const key = canonicalVocabKey(c.familyId || c.id);
      const e = masteryMap[key];
      if (listFilter === 'all' && e?.status === 'unknown' && (e.dueAfter || 0) > seenCount) return false;
      return true;
    });
    const activeSet = nonWaiting.length ? nonWaiting : pool;
    const fresh = activeSet.filter(c => {
      const key = canonicalVocabKey(c.familyId || c.id);
      return key !== lastWordKey && !sessionSeen.has(key);
    });
    const pickFrom = fresh.length ? fresh : activeSet.filter(c => canonicalVocabKey(c.familyId || c.id) !== lastWordKey);
    const finalSet = pickFrom.length ? pickFrom : activeSet;
    const card = finalSet[Math.floor(Math.random() * finalSet.length)];
    return {card, remainingCount: pool.length};
  };

  const paint = () => {
    let checked = false;
    let hintUsed = false;
    let copyMode = false;
    refreshVocabStats();
    custom.onMasteryChange?.();

    const {card, remainingCount} = pickNextCard();
    if (!card) {
      const s = summarizeVocabMastery(allFlashcards(), getState().vocabMastery);
      if (listFilter === 'unknown') {
        area.innerHTML = `<p role="status">У списку «Не знаю» поки порожньо для обраного фільтра. Усі слова або вивчені, або ще не переглянуті!</p>`;
      } else {
        area.innerHTML = `<p role="status">Усі слова цього фільтра вже у списку «Знаю»! Знаю: <b>${s.knownCount}</b> · Не знаю: <b>${s.unknownCount}</b>.</p>`;
      }
      return;
    }

    const masteryMap = getState().vocabMastery || {};
    const wordKey = canonicalVocabKey(card.familyId || card.id);
    lastWordKey = wordKey;
    sessionSeen.add(wordKey);
    const wordEntry = masteryMap[wordKey];
    const expected = String(card.back).split('\n')[0];
    const enPhrase = card.reverse ? expected.split(/[;,]/)[0].trim() : String(card.front || '').split('\n')[0].trim();
    const enVoice = typeof speechSynthesis !== 'undefined' ? speechSynthesis.getVoices().find(v => /^en([_-]|$)/i.test(v.lang || '')) : null;
    const lvlBadge = card.vocabLevel ? `<span class="badge">${escapeHTML(card.vocabLevel)}</span>` : '';
    const topicBadge = card.vocabTopic ? `<span class="muted">${escapeHTML(vocabDeckTitles[card.vocabTopic] || card.vocabTopic)}</span>` : '';
    const statusBadge = wordEntry?.status === 'unknown'
      ? `<span class="badge vocab-badge-unknown">Не знаю · ${wordEntry.streak || 0}/2</span>`
      : wordEntry?.status === 'known' ? `<span class="badge vocab-badge-known">Знаю</span>` : '';

    area.innerHTML = `
      <p>Слово № <b>${askedCount + 1}</b> · правильно <b>${correct}</b> · серія <b>${streak}</b> · у черзі <b>${remainingCount}</b> ${lvlBadge} ${statusBadge} ${topicBadge}</p>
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
      askedCount++;
      streak = 0;
      getState().vocabSeenCount = (Number(getState().vocabSeenCount) || 0) + 1;
      recordVocabOutcome(getState().vocabMastery, wordKey, 'unknown', Date.now(), getState().vocabSeenCount);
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
        if (res.ok) paint();
        else {
          const firstExpected = expected.split(/[;,]/)[0].trim();
          feedbackEl.textContent = `Введи переклад «${firstExpected}» без помилок (або натисни «Пропустити →»).`;
          input.focus();
        }
        return;
      }
      if (checked) return;
      if (!String(input.value || '').trim()) {
        feedbackEl.textContent = 'Введи переклад або натисни «Не знаю».';
        input.focus();
        return;
      }
      checked = true;
      askedCount++;
      getState().vocabSeenCount = (Number(getState().vocabSeenCount) || 0) + 1;
      const res = checkTypedAnswer(expected, input.value);
      const ex = card.example_sentence ? ` · Приклад: ${card.example_sentence}${card.example_ua ? ' (' + card.example_ua + ')' : ''}` : '';
      if (res.ok) {
        correct++;
        streak++;
        const outcome = recordVocabOutcome(getState().vocabMastery, wordKey, 'known', Date.now(), getState().vocabSeenCount);
        getState().cardSchedule = reviewLeitner(getState().cardSchedule, card.flashId, 'known');
        if (outcome.graduated) feedbackEl.textContent = `✓ Точно! (2/2 — перенесено з «Не знаю» до «Знаю» і більше не повторюватиметься!) ${expected}${ex}`;
        else if (outcome.status === 'unknown') feedbackEl.textContent = `✓ Точно! (${outcome.streak}/2 — повернеться через 50–100 слів; ще 1 правильна відповідь і перейде в «Знаю») ${expected}${ex}`;
        else feedbackEl.textContent = `✓ Точно! Додано до «Знаю» (більше не повторюватиметься). ${expected}${ex}`;
      } else {
        streak = 0;
        recordVocabOutcome(getState().vocabMastery, wordKey, 'unknown', Date.now(), getState().vocabSeenCount);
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

    nextBtn.addEventListener('click', paint);
  };

  paint();
}
