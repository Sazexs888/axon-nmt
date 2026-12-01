// Extracted from app.js (task 66, stage 3). Shared app state and helpers come through `ctx`
// (live getters/setters defined in app.js), so behaviour is unchanged.
import {showToast, $, emptyStateMarkup} from './dom.js';
import {masteryReviewStatus} from './recommenders.js';
import {questionsFor, isEligibleRandomQuestion, pluralUk, FORMS, selectTopicQuiz, randomSample, latestWrongQuestionIds} from './model.js';

export function createPracticeStarts(ctx) {
  function startOfficialYearPractice(subjectId, year) {
    cancelPendingStarts();
    const subject = ctx.getSubject(subjectId);
    const questions = (subject?.questions || []).filter(question => Number(question.format_year) === Number(year)
      && question.source && /^(ucocyao|lrczno|zno)-/.test(question.source));
    if (!questions.length) { showToast(`Для ${year} року в цьому предметі завдань поки немає.`); return; }
    ctx.selectedSubject = subjectId;
    ctx.lessonView = null;
    ctx.setMode('learn');
    ctx.questionPool = questions.map(question => ({...question, subjectId}));
    ctx.poolIndex = 0;
    ctx.session = {mode: 'learn', answered: 0, correct: 0, picks: {}, started: Date.now(), finite: true};
    ctx.showQuestion();
    ctx.navigate('practice');
  }

  async function startOfficialTopicPractice(topicId) {
    cancelPendingStarts();
    if (ctx.content.ensureOfficialMathLoaded) {
      try { await ctx.content.ensureOfficialMathLoaded(2026); }
      catch (error) { console.error('Не вдалося завантажити офіційний банк математики', error); showToast('Не вдалося завантажити завдання. Перевір з’єднання й спробуй ще раз.'); return; }
    }
    const mastery = ctx.getMastery({id: topicId});
    if (mastery.n < 3 || mastery.p < 0.8) { showToast('Спершу заверши базові вправи з цієї теми.'); return; }
    ctx.questionPool = ctx.allQuestions().filter(q => q.topic === topicId && q.source === 'ucocyao-nmt-2026-math-demo').map(q => ({...q, subjectId: 'math'}));
    if (!ctx.questionPool.length) { showToast('Для цієї теми немає офіційного завдання в локальному наборі.'); return; }
    ctx.poolIndex = 0; ctx.selectedSubject = 'math';
    ctx.session = {mode: 'learn', answered: 0, correct: 0, picks: {}, started: Date.now(), finite: true};
    $('#exam-note').hidden = false;
    $('#exam-note').textContent = 'Завдання з офіційного демонстраційного матеріалу УЦОЯО. Воно доступне після базового маршруту; відповідь і пояснення відкриваються після спроби.';
    ctx.showQuestion(); ctx.requestReveal(); ctx.navigate('practice');
  }

  function startWeakPractice(topicId = '', subjectOnly = '') {
    cancelPendingStarts();
    const topics = ctx.allTopics();
    const now = Date.now();
    const weakOrder = topics.slice().sort((a, b) => {
      const ma = ctx.getMastery(a), mb = ctx.getMastery(b);
      const sa = ma.n ? ma.p : ctx.bkt.p_init, sb = mb.n ? mb.p : ctx.bkt.p_init;
      return sa - sb || Number(ma.n > 0) - Number(mb.n > 0) || topics.indexOf(a) - topics.indexOf(b);
    });
    // A mastered topic is not a weakness.  Keep it available only when its
    // scheduled review is due, otherwise a short "тільки слабке" session should
    // focus on unresolved evidence.
    const activeWeak = weakOrder.filter(topic => {
      if (topicId && topic.id === topicId) return true;
      const rows = ctx.learnerAttempts().filter(a => a.topic === topic.id && ['learn','lesson','diagnostic','mistakes'].includes(a.mode));
      const mastery = ctx.getMastery(topic);
      return !masteryReviewStatus(rows, topic.id, mastery, now).mastered || masteryReviewStatus(rows, topic.id, mastery, now).due;
    });
    const preferred = (topicId ? [ctx.topicById(topicId), ...activeWeak.filter(t => t.id !== topicId)] : activeWeak)
      .filter(topic => topic && (!subjectOnly || topic.subjectId === subjectOnly));
    const available = ctx.content.subjects.filter(subject => !subjectOnly || subject.id === subjectOnly).flatMap(subject => questionsFor('practice', subject.questions)
      .filter(q => isEligibleRandomQuestion(q) && (q.source !== 'ucocyao-nmt-2026-math-demo' || (ctx.getMastery({id: q.topic}).n >= 3 && ctx.getMastery({id: q.topic}).p >= 0.8)) && ['single_choice','multiple_choice','matching','ordering','short_answer','cloze_choice',undefined].includes(q.type))
      .map(q => ({...q, subjectId: subject.id})));
    const byTopic = new Map();
    for (const question of available) { const rows = byTopic.get(question.topic) || []; rows.push(question); byTopic.set(question.topic, rows); }
    const selected = [];
    const primarySkill = question => question.skills?.[0] || question.topic;
    for (const topic of preferred.filter(Boolean)) {
      const skillGroups = new Map();
      for (const question of byTopic.get(topic.id) || []) {
        const key = primarySkill(question), group = skillGroups.get(key) || [];
        group.push(question); skillGroups.set(key, group);
      }
      for (const group of skillGroups.values()) {
        for (const question of group) {
          if (selected.length >= 15) break;
          selected.push(question);
        }
        if (selected.length >= 15) break;
      }
      if (selected.length >= 15) break;
    }
    if (!selected.length) { showToast('Для слабких тем ще немає доступних завдань.'); return; }
    ctx.questionPool = selected;
    ctx.poolIndex = 0;
    ctx.selectedSubject = ctx.questionPool[0].subjectId;
    ctx.session = {mode: 'weakOnly', answered: 0, correct: 0, picks: {}, started: Date.now(), finite: true, routeTopicId: topicId, topicStreak: 0, streakSkill: ''};
    $('#exam-note').hidden = false;
    $('#exam-note').textContent = 'Коротка добірка до 15 завдань за слабкими темами й навичками. Оцінка попередня; демо й перевірки уроків виключені.';
    $('#hint-button').disabled = false;
    $('#save-question').disabled = false;
    ctx.setMode('learn'); ctx.showQuestion(); ctx.requestReveal(); ctx.navigate('practice');
  }

  function startTopicMini(topicId) {
    cancelPendingStarts();
    startWeakPractice(topicId);
    if (ctx.session.mode === 'weakOnly') {
      ctx.questionPool = ctx.questionPool.filter(q => q.topic === topicId).slice(0, 5);
      ctx.session.routeTopicId = topicId;
      if (!ctx.questionPool.length) { startWeakPractice(); return; }
      // The weak-practice note says «до 15 завдань»; this button promises 5 from one topic (live pilot check, 25.11.2026).
      $('#exam-note').textContent = `Коротка добірка: ${ctx.questionPool.length} ${pluralUk(ctx.questionPool.length, FORMS.task)} з теми «${ctx.topicById(topicId)?.title || ''}». Оцінка попередня.`;
      ctx.poolIndex = 0; ctx.showQuestion();
    }
  }

  async function startTopicTest() {
    cancelPendingStarts();
    const req = ctx.practiceRequest;
    const subject = ctx.getSubject($('#quiz-subject').value);
    const topicIds = [...$('#quiz-topic').selectedOptions].map(o => o.value);
    if (!subject || !topicIds.length) { showToast('Обери принаймні одну тему.'); return; }
    if (!await ctx.ensureSubjectContent(subject.id) || req !== ctx.practiceRequest) return;
    const loadedSubject = ctx.getSubject(subject.id);
    const questions = loadedSubject.questions.map(q => ({...q, subjectId: loadedSubject.id}));
    ctx.questionPool = selectTopicQuiz(questions, topicIds, Number($('#quiz-count').value));
    if (!ctx.questionPool.length) { showToast('У вибраних темах немає доступних завдань.'); return; }
    const timerMinutes = Math.max(0, Number($('#quiz-timer').value) || 0);
    ctx.session = {mode: 'topicQuiz', answered: 0, correct: 0, picks: {}, started: Date.now(), finite: true, timerSeconds: timerMinutes * 60};
    ctx.poolIndex = 0; ctx.setMode('learn'); ctx.showQuestion(); ctx.requestReveal(); ctx.navigate('practice');
  }

  /** Any new session start makes a still-loading earlier request (e.g. «Помилки») stale, so it cannot replace the new one. */
  function cancelPendingStarts() { ctx.practiceRequest++; ctx.practiceStarting = false; }

  function startPractice(subjectId = ctx.selectedSubject, topicId = null, mode = 'learn', includeExtra = false, token = ++ctx.practiceRequest) {
    if (token !== ctx.practiceRequest) return;
    const resume = ready => { ctx.practiceStarting = false; if (ready && token === ctx.practiceRequest) startPractice(subjectId, topicId, mode, includeExtra, token); };
    // Bookmarks, mistakes and the random set span every bank: load them all first,
    // otherwise saved items from a not-yet-opened subject silently disappear.
    if (['mistakes', 'bookmarks', 'random20'].includes(mode) && !ctx.allContentReady) {
      ctx.practiceStarting = true;
      void ctx.ensureAllOfficialContent().then(resume);
      return;
    }
    if (subjectId === 'math' && ctx.content.ensureGeneratedMathLoaded && !ctx.content.isGeneratedMathLoaded()) {
      ctx.practiceStarting = true;
      void ctx.ensureGeneratedMathContent().then(resume);
      return;
    }
    if (ctx.content.isSubjectLoaded && !ctx.content.isSubjectLoaded(subjectId)) {
      ctx.practiceStarting = true;
      void ctx.ensureSubjectContent(subjectId, topicId).then(resume);
      return;
    }
    ctx.selectedSubject = subjectId;
    const subject = ctx.getSubject(subjectId);
    if (!subject) return;
    const allPractice = ctx.content.subjects.flatMap(s => questionsFor('practice', s.questions).filter(isEligibleRandomQuestion).map(q => ({...q, subjectId: s.id})));
    const allBookmarkedQuestions = ctx.allQuestions().map(q => ({...q, subjectId: ctx.topicById(q.topic)?.subjectId || q.subjectId}));
    const practice = questionsFor('practice', subject.questions).filter(q => q.source !== 'ucocyao-nmt-2026-math-demo' || (ctx.getMastery({id: q.topic}).n >= 3 && ctx.getMastery({id: q.topic}).p >= 0.8)).map(q => ({...q, subjectId}));
    const extraPractice = includeExtra && topicId ? questionsFor('extra_practice', subject.questions).filter(q => q.topic === topicId).map(q => ({...q, subjectId})) : [];
    let eligible = includeExtra
      ? extraPractice
      : practice.filter(q => !topicId || q.topic === topicId);
    if (mode === 'learn' && !topicId) {
      const masteryByTopic = new Map(ctx.allTopics().map(topic => [topic.id, ctx.getMastery(topic)]));
      const grouped = new Map();
      for (const item of eligible) { const rows = grouped.get(item.topic) || []; rows.push(item); grouped.set(item.topic, rows); }
      const diffPref = $('#practice-difficulty')?.value || 'adaptive';
      const weakFirst = [...grouped.entries()].sort((a, b) => {
        const ma = masteryByTopic.get(a[0]), mb = masteryByTopic.get(b[0]);
        return (ma?.n ? ma.p : ctx.bkt.p_init) - (mb?.n ? mb.p : ctx.bkt.p_init);
      });
      if (diffPref !== 'adaptive') {
        const targetDiff = Number(diffPref);
        const exactAll = weakFirst.flatMap(([, rows]) => randomSample(rows.filter(q => ctx.difficultyLevel(q) === targetDiff), rows.length));
        const nearAll = weakFirst.flatMap(([, rows]) => randomSample(rows, rows.length).sort((a, b) => Math.abs(ctx.difficultyLevel(a) - targetDiff) - Math.abs(ctx.difficultyLevel(b) - targetDiff)));
        eligible = exactAll.length ? [...exactAll, ...nearAll.filter(q => ctx.difficultyLevel(q) !== targetDiff)] : nearAll;
      } else {
        eligible = weakFirst.flatMap(([tId, rows]) => {
          const m = masteryByTopic.get(tId);
          const p = m?.n ? m.p : ctx.bkt.p_init;
          const targetDiff = p < 0.45 ? 1 : (p < 0.75 ? 2 : 3);
          return randomSample(rows, rows.length).sort((a, b) => Math.abs(ctx.difficultyLevel(a) - targetDiff) - Math.abs(ctx.difficultyLevel(b) - targetDiff));
        });
      }
    }
    if (mode === 'mistakes') {
      const failedIds = latestWrongQuestionIds(ctx.state.attempts, ctx.state.errorLogClearedAt || 0);
      ctx.questionPool = failedIds.map(id => allPractice.find(q => q.id === id)).filter(Boolean);
    } else if (mode === 'bookmarks') {
      ctx.questionPool = ctx.state.bookmarks.map(id => allBookmarkedQuestions.find(q => q.id === id)).filter(Boolean);
    } else if (mode === 'flashcards') {
      ctx.questionPool = practice;
    } else if (mode === 'random20') {
      // Five per subject, balanced by difficulty (or filtered to chosen difficulty).
      const diffPref = $('#practice-difficulty')?.value || 'adaptive';
      const bySubject = new Map();
      for (const q of allPractice) { const rows = bySubject.get(q.subjectId) || []; rows.push(q); bySubject.set(q.subjectId, rows); }
      const picked = [...bySubject.values()].flatMap(rows => {
        if (diffPref !== 'adaptive') {
          const exact = rows.filter(q => ctx.difficultyLevel(q) === Number(diffPref));
          if (exact.length >= 5) return randomSample(exact, 5);
        }
        const d1 = randomSample(rows.filter(q => ctx.difficultyLevel(q) === 1), 2);
        const d2 = randomSample(rows.filter(q => ctx.difficultyLevel(q) === 2), 2);
        const d3 = randomSample(rows.filter(q => ctx.difficultyLevel(q) === 3), 1);
        const mix = [...d1, ...d2, ...d3];
        if (mix.length < 5) {
          const seen = new Set(mix.map(x => x.id));
          mix.push(...randomSample(rows.filter(x => !seen.has(x.id)), 5 - mix.length));
        }
        return mix.slice(0, 5);
      });
      const rest = allPractice.filter(q => !picked.includes(q));
      ctx.questionPool = randomSample([...picked, ...randomSample(rest, Math.max(0, 20 - picked.length))], 20);
    } else {
      ctx.questionPool = (eligible.length ? eligible : practice);
    }
    // A topic without its own tasks silently became «the whole subject»: say so instead.
    const topicFallback = Boolean(topicId && !includeExtra && mode === 'learn' && !eligible.length && ctx.questionPool.length);
    if (!ctx.questionPool.length) {
      const message = mode === 'mistakes' ? 'Помилок для повторення поки немає. Неправильні відповіді з’являться тут після тренування.' : mode === 'bookmarks' ? 'Обране поки порожнє. Натисни ☆ біля завдання, щоб зберегти його.' : 'Для цієї теми ще немає завдань.';
      showToast(message);
      ctx.currentQuestion = null;
      ctx.session = {mode, answered: 0, correct: 0, started: Date.now()};
      $('#question-prompt').textContent = message;
      $('#answer-list').innerHTML = emptyStateMarkup(
        mode === 'mistakes' ? 'Немає помилок для повторення' : mode === 'bookmarks' ? 'Обране поки порожнє' : 'Завдань поки немає',
        message,
        mode === 'mistakes' ? 'До тренування' : 'Обрати предмет',
        mode === 'mistakes' ? 'practice' : 'subjects',
      );
      $('#answer-feedback').hidden = true;
      $('#exam-note').hidden = true;
      // Nothing to solve: the previous task's figure, counter and draft pad must not linger.
      $('#question-stimulus').hidden = true;
      $('#question-workpad').hidden = true;
      $('#question-count').textContent = 'Немає завдань';
      $('#question-topic').textContent = '';
      $('#submit-answer').hidden = true;
      $('#next-question').hidden = true;
      $('#hint-button').disabled = true;
      $('#save-question').disabled = true;
      return;
    }
    const notes = {
      mistakes: `Повторюються завдання, де остання відповідь була неправильною. Після відповіді одразу побачиш розбір.`,
      bookmarks: `Збережені тобою завдання; це приватний список у цьому браузері.`,
      flashcards: `Картка показує завдання; спробуй пригадати відповідь, перш ніж відкрити пояснення.`,
      random20: `20 випадкових завдань: по 5 з кожного з чотирьох предметів.`
    };
    $('#exam-note').hidden = !notes[mode];
    if (notes[mode]) $('#exam-note').textContent = notes[mode];
    if (topicFallback) {
      $('#exam-note').hidden = false;
      $('#exam-note').textContent = `Для теми «${ctx.topicById(topicId)?.title || topicId}» окремих завдань поки немає, тому тут завдання з усього предмета.`;
    }
    if (includeExtra && extraPractice.length) {
      $('#exam-note').hidden = false;
      $('#exam-note').textContent = `Додаткові варіанти для теми. У звичайному тренуванні показуються 3 приклади кожного шаблону; ці запитання відкрили окремо на прохання учня.`;
    }
    ctx.poolIndex = 0;
    ctx.session = {mode, answered: 0, correct: 0, picks: {}, started: Date.now(), finite: mode !== 'learn'};
    $('#hint-button').disabled = false;
    $('#save-question').disabled = false;
    ctx.renderSubjectCards();
    ctx.showQuestion();
    if (topicId || mode !== 'learn' || includeExtra) ctx.requestReveal();
  }

  return {startOfficialYearPractice, startOfficialTopicPractice, startWeakPractice, startTopicMini, startTopicTest, cancelPendingStarts, startPractice};
}
