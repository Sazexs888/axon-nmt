import {reviewLeitner} from './model.js';
import {canonicalVocabKey, recordVocabOutcome, summarizeVocabMastery} from './vocab_mastery.js';

const promptFace = text => String(text ?? '').split('\n')[0].replace(/\s*Приклад:.*$/su, '').trim();

export async function runTypedVocabQuiz({
  $, escapeHTML, getState, saveState, allFlashcards, gameCards, loadCardGames,
  vocabDeckTitles, refreshVocabStats, roundSize = 10, opts = {},
}) {
  const {deterministicSample, checkTypedAnswer} = await loadCardGames();
  const isCustomOpts = opts && typeof opts === 'object' && !('target' in opts) && !('currentTarget' in opts);
  const custom = isCustomOpts ? opts : {};
  const area = custom.areaEl || $('#card-game-area');
  const dir = custom.dir || $('#vocab-quiz-dir')?.value || 'en-ua';
  const lvl = custom.lvl || $('#vocab-quiz-level')?.value || 'all';
  const listFilter = custom.listFilter || $('#vocab-quiz-list')?.value || 'all';
  getState().vocabMastery ||= {};
  const masteryMap = getState().vocabMastery;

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
    pool = deterministicSample(basePool, Date.now(), Math.min(roundSize, basePool.length));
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
    const pickedRest = deterministicSample(restPool, Date.now() + 1, Math.max(0, Math.min(roundSize - pickedDue.length, restPool.length)));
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
      const s = summarizeVocabMastery(allFlashcards(), getState().vocabMastery);
      area.innerHTML = `<p role="status">Раунд завершено: <b>${correct} із ${pool.length}</b>. У списку «Знаю»: <b>${s.knownCount}</b>, «Не знаю»: <b>${s.unknownCount}</b>.</p><div class="card-actions"><button class="primary-button" id="typed-again">Ще раунд (${Math.min(roundSize, basePool.length)} слів)</button>${s.unknownCount > 0 && listFilter !== 'unknown' ? '<button class="subtle-button" id="typed-practice-unknown">Повторити «Не знаю»</button>' : ''}</div>`;
      area.querySelector('#typed-again')?.addEventListener('click', () => runTypedVocabQuiz({$, escapeHTML, getState, saveState, allFlashcards, gameCards, loadCardGames, vocabDeckTitles, refreshVocabStats, roundSize, opts: custom}));
      area.querySelector('#typed-practice-unknown')?.addEventListener('click', () => runTypedVocabQuiz({$, escapeHTML, getState, saveState, allFlashcards, gameCards, loadCardGames, vocabDeckTitles, refreshVocabStats, roundSize, opts: {...custom, listFilter: 'unknown'}}));
      return;
    }
    const card = pool[index];
    const wordKey = canonicalVocabKey(card.familyId || card.id);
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
        if (res.ok) { index++; paint(); }
        else {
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
        const outcome = recordVocabOutcome(getState().vocabMastery, wordKey, 'known', Date.now(), getState().vocabSeenCount);
        getState().cardSchedule = reviewLeitner(getState().cardSchedule, card.flashId, 'known');
        if (outcome.graduated) feedbackEl.textContent = `✓ Точно! (2/2 — перенесено з «Не знаю» до «Знаю»!) ${expected}${ex}`;
        else if (outcome.status === 'unknown') feedbackEl.textContent = `✓ Точно! (${outcome.streak}/2 — повернеться через 50–100 слів; ще 1 правильна відповідь і перейде в «Знаю») ${expected}${ex}`;
        else feedbackEl.textContent = `✓ Точно! ${expected}${ex}`;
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
    nextBtn.addEventListener('click', () => { index++; paint(); });
  };
  if (pool.length) paint(); else area.textContent = 'Карток поки немає.';
}
