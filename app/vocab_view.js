import {canonicalVocabKey, filterVocabWords, setVocabStatus, summarizeVocabMastery} from './vocab_mastery.js';

export function createVocabView({$, $$, escapeHTML, escapeAttr, getState, saveState, cards}) {
  let activeList = 'all';
  let pageSize = 60;
  let bound = false;

  function populateTopics(allCards) {
    const sel = $('#vocab-page-topic');
    if (!sel || sel.options.length > 1) return;
    const topics = [...new Set(allCards.filter(c => c.vocabWord && c.vocabTopic).map(c => c.vocabTopic))].sort();
    const titles = cards.vocabDeckTitles || {};
    sel.innerHTML = `<option value="all">Усі теми</option>` + topics.map(t =>
      `<option value="${escapeAttr(t)}">${escapeHTML(titles[t] || t)}</option>`
    ).join('');
  }

  function render() {
    const pageEl = $('#page-vocab');
    if (!pageEl) return;
    const allCards = cards.allFlashcards();
    populateTopics(allCards);
    getState().vocabMastery ||= {};
    const mastery = getState().vocabMastery;
    const summary = summarizeVocabMastery(allCards, mastery);

    const setVal = (id, val) => { const el = $(id); if (el) el.textContent = String(val); };
    setVal('#vocab-count-all', summary.total);
    setVal('#vocab-count-known', summary.knownCount);
    setVal('#vocab-count-unknown', summary.unknownCount);
    setVal('#vocab-count-unseen', summary.unseenCount);
    const trainUnknownBtn = $('#vocab-train-unknown');
    if (trainUnknownBtn) {
      trainUnknownBtn.textContent = `Тренувати «Не знаю» (${summary.unknownCount})`;
      trainUnknownBtn.disabled = summary.unknownCount === 0;
    }

    $$('[data-vocab-tab]').forEach(btn => {
      const on = btn.dataset.vocabTab === activeList;
      btn.classList.toggle('active', on);
      btn.setAttribute('aria-selected', String(on));
    });

    const level = $('#vocab-page-level')?.value || 'all';
    const topic = $('#vocab-page-topic')?.value || 'all';
    const query = $('#vocab-page-search')?.value || '';
    const filtered = filterVocabWords(allCards, mastery, {list: activeList, level, topic, query});

    const listEl = $('#vocab-word-list');
    const infoEl = $('#vocab-list-info');
    if (!listEl) return;

    if (infoEl) {
      infoEl.textContent = filtered.length
        ? `Показано ${Math.min(pageSize, filtered.length)} із ${filtered.length} слів`
        : 'За обраним фільтром слів не знайдено.';
    }

    if (!filtered.length) {
      const emptyHint = activeList === 'unknown'
        ? 'Список «Не знаю» порожній! Натискай «Не знаю» у квізі або позначай слова кнопкою «Не знаю».'
        : activeList === 'known'
          ? 'У списку «Знаю» поки немає слів. Пройди квіз або познач знайомі слова.'
          : 'Спробуй змінити рівень, тему або пошуковий запит.';
      listEl.innerHTML = `<p class="empty-copy">${escapeHTML(emptyHint)}</p>`;
      const moreBtn = $('#vocab-load-more');
      if (moreBtn) moreBtn.hidden = true;
      return;
    }

    const titles = cards.vocabDeckTitles || {};
    const enVoice = typeof speechSynthesis !== 'undefined' ? speechSynthesis.getVoices().find(v => /^en([_-]|$)/i.test(v.lang || '')) : null;
    const slice = filtered.slice(0, pageSize);

    listEl.innerHTML = slice.map(word => {
      const key = canonicalVocabKey(word.vocabKey || word.familyId || word.id);
      const entry = mastery[key];
      const st = entry?.status || 'unseen';
      const statusHtml = st === 'known'
        ? `<span class="badge vocab-badge-known">Знаю ✓</span>`
        : st === 'unknown'
          ? `<span class="badge vocab-badge-unknown">Не знаю · ${entry?.streak || 0}/2</span>`
          : `<span class="badge">Нове</span>`;
      const topicTitle = word.vocabTopic ? (titles[word.vocabTopic] || word.vocabTopic) : '';
      const exHtml = word.example_sentence
        ? `<p class="vocab-row-example muted">${escapeHTML(word.example_sentence)}${word.example_ua ? ` — ${escapeHTML(word.example_ua)}` : ''}</p>`
        : '';
      return `
        <article class="vocab-row" data-vocab-key="${escapeAttr(key)}">
          <div class="vocab-row-main">
            <div class="vocab-row-head">
              <strong class="vocab-row-en">${escapeHTML(word.front)}</strong>
              ${word.vocabLevel ? `<span class="badge">${escapeHTML(word.vocabLevel)}</span>` : ''}
              ${statusHtml}
              ${topicTitle ? `<span class="muted vocab-row-topic">${escapeHTML(topicTitle)}</span>` : ''}
            </div>
            <p class="vocab-row-ua">${escapeHTML(word.back)}</p>
            ${exHtml}
          </div>
          <div class="vocab-row-actions">
            ${enVoice ? `<button type="button" class="subtle-button" data-vocab-speak="${escapeAttr(word.front)}" aria-label="Озвучити ${escapeAttr(word.front)}">🔊</button>` : ''}
            <button type="button" class="${st === 'known' ? 'primary-button' : 'subtle-button'}" data-vocab-mark="known" data-vocab-id="${escapeAttr(key)}">Знаю</button>
            <button type="button" class="${st === 'unknown' ? 'primary-button' : 'subtle-button'}" data-vocab-mark="unknown" data-vocab-id="${escapeAttr(key)}">Не знаю</button>
          </div>
        </article>`;
    }).join('');

    const moreBtn = $('#vocab-load-more');
    if (moreBtn) {
      moreBtn.hidden = filtered.length <= pageSize;
      moreBtn.textContent = `Показати ще (${filtered.length - pageSize})`;
    }
  }

  function bindEvents() {
    if (bound) return;
    bound = true;

    $$('[data-vocab-tab]').forEach(btn => btn.addEventListener('click', () => {
      activeList = btn.dataset.vocabTab || 'all';
      pageSize = 60;
      render();
    }));

    ['#vocab-page-level', '#vocab-page-topic'].forEach(sel => {
      $(sel)?.addEventListener('change', () => { pageSize = 60; render(); });
    });
    $('#vocab-page-search')?.addEventListener('input', () => { pageSize = 60; render(); });

    $('#vocab-load-more')?.addEventListener('click', () => {
      pageSize += 60;
      render();
    });

    $('#vocab-word-list')?.addEventListener('click', event => {
      const speakBtn = event.target.closest('[data-vocab-speak]');
      if (speakBtn && typeof speechSynthesis !== 'undefined') {
        const phrase = speakBtn.dataset.vocabSpeak;
        const enVoice = speechSynthesis.getVoices().find(v => /^en([_-]|$)/i.test(v.lang || ''));
        if (enVoice && phrase) {
          const u = new SpeechSynthesisUtterance(phrase);
          u.voice = enVoice;
          u.lang = enVoice.lang;
          speechSynthesis.cancel();
          speechSynthesis.speak(u);
        }
        return;
      }
      const markBtn = event.target.closest('[data-vocab-mark]');
      if (!markBtn) return;
      const key = markBtn.dataset.vocabId;
      const nextStatus = markBtn.dataset.vocabMark;
      getState().vocabMastery ||= {};
      const cur = getState().vocabMastery[key]?.status;
      setVocabStatus(getState().vocabMastery, key, cur === nextStatus ? null : nextStatus);
      saveState();
      cards.refreshVocabStats?.();
      render();
    });

    const startQuiz = listFilter => {
      const areaEl = $('#vocab-trainer-area');
      if (!areaEl) return;
      void cards.startTypedGame({
        areaEl,
        dir: $('#vocab-page-dir')?.value || 'en-ua',
        lvl: $('#vocab-page-level')?.value || 'all',
        topic: $('#vocab-page-topic')?.value || 'all',
        listFilter,
        onMasteryChange: render,
      }).catch(() => {});
    };

    $('#vocab-train-all')?.addEventListener('click', () => startQuiz(activeList));
    $('#vocab-train-unknown')?.addEventListener('click', () => startQuiz('unknown'));
  }

  function open() {
    bindEvents();
    render();
  }

  return {open, render};
}
