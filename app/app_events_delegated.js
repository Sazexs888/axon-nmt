// Extracted from app.js (task 66, stage 3). Shared app state and helpers come through `ctx`
// (live getters/setters defined in app.js), so behaviour is unchanged.
import {$, showToast, $$} from './dom.js';
import {hasPurpose} from './model.js';
import {isPilotSubjectInScope} from './pilot.js';

export function createDelegatedEvents(ctx) {
  function bindEventsE() {
    $('#lesson-prev').addEventListener('click', () => { if (ctx.lessonView) ctx.goLessonStep(ctx.lessonView.step - 1); });
    $('#lesson-next').addEventListener('click', () => { if (ctx.lessonView) ctx.goLessonStep(ctx.lessonView.step + 1); });
    ['#log-subject', '#log-topic', '#log-period', '#log-type'].forEach(id => $(id).addEventListener('change', ctx.renderErrorLog));
    $('#clear-log').addEventListener('click', ctx.clearErrorLog);
    // Delegated: these buttons are re-rendered often (feedback, topic list, error log).
    document.addEventListener('click', async event => {
      const el = event.target.closest('[data-open-lesson],[data-diagnostic],[data-practice-topic],[data-extra-practice-topic],[data-exam-jump],[data-exam-finish],[data-exam-nav-toggle],[data-exam-review],[data-lesson-step],[data-page-link],[data-open-question],[data-open-card-search],[data-page],[data-hub-action],[data-subject],[data-placement-next],[data-weak-topic],[data-placement-practice],[data-placement-plan],[data-route-topic],[data-zero-start],[data-zero-resume],[data-zero-cancel],[data-official-topic],#restart-placement');
      if (!el) return;
      if (el.hasAttribute('data-exam-jump')) ctx.jumpToExamQuestion(Number(el.dataset.examJump));
      else if (el.hasAttribute('data-exam-finish')) ctx.requestFinishExam();
      else if (el.hasAttribute('data-exam-nav-toggle')) { ctx.examNavOpen = !ctx.examNavOpen; el.setAttribute('aria-expanded', String(ctx.examNavOpen)); const body = $('#exam-question-grid'); if (body) body.hidden = !ctx.examNavOpen; }
      else if (el.dataset.examReview) {
        const record = (ctx.state.examHistory || []).find(row => row.id === el.dataset.examReview);
        const subject = record?.examType?.match(/^mock(Math|English|Ukrainian|History)/)?.[1]?.toLowerCase();
        const subjectId = subject === 'math' ? 'math' : subject === 'english' ? 'english' : subject === 'ukrainian' ? 'ukrainian' : subject === 'history' ? 'history' : null;
        if (subjectId) { await ctx.ensureSubjectContent(subjectId); await ctx.content.ensureGeminiPack2Mocks?.(subjectId); await ctx.content.ensureVektor1Mocks?.(subjectId); }
        ctx.startExamErrorReview(el.dataset.examReview);
      }
      else if (el.hasAttribute('data-placement-next')) ctx.placement.renderQuestion();
      else if (el.dataset.weakTopic) { const topic = ctx.topicById(el.dataset.weakTopic); if (topic && await ctx.ensureSubjectContent(topic.subjectId, topic.id)) ctx.startTopicMini(el.dataset.weakTopic); }
      else if (el.dataset.routeTopic) { const topic = ctx.topicById(el.dataset.routeTopic); if (topic) { await ctx.ensureSubjectContent(topic.subjectId, topic.id); if (ctx.topicById(el.dataset.routeTopic)) await ctx.startZeroRoute(el.dataset.routeTopic); } }
      else if (el.dataset.officialTopic) void ctx.startOfficialTopicPractice(el.dataset.officialTopic);
      else if (el.dataset.extraPracticeTopic) {
        const topic = ctx.topicById(el.dataset.extraPracticeTopic);
        if (topic && await ctx.ensureSubjectContent(topic.subjectId, topic.id)) {
          ctx.setMode('learn'); ctx.startPractice(topic.subjectId, topic.id, 'learn', true); ctx.navigate('practice');
        }
      }
      else if (el.hasAttribute('data-zero-start')) await ctx.startZeroRoute(el.dataset.zeroStart, 'base');
      else if (el.hasAttribute('data-zero-resume')) await ctx.resumeZeroRoute();
      else if (el.hasAttribute('data-zero-cancel')) { ctx.state.zeroRoute = null; ctx.saveState(); ctx.renderLearningRoute(); }
      else if (el.dataset.placementPractice) ctx.startTopicMini(el.dataset.placementPractice);
      else if (el.dataset.placementPlan) {
        const id = el.dataset.placementPlan;
        ctx.state.planner.focusTopics = [...new Set([...(ctx.state.planner.focusTopics || []).filter(x => ctx.topicById(x)), id])].slice(-10);
        ctx.saveState(); ctx.navigate('planner'); showToast('Тему додано до пріоритетів планера.');
      }
      else if (el.id === 'restart-placement') { ctx.placement.reset(); ctx.placement.start(); }
      else if (el.dataset.openLesson) { const topic = ctx.topicById(el.dataset.openLesson); if (topic) { await ctx.ensureSubjectContent(topic.subjectId, topic.id); if (ctx.topicById(el.dataset.openLesson)?.lesson) ctx.openLesson(el.dataset.openLesson); } }
      else if (el.dataset.diagnostic) ctx.openDiagnostic(el.dataset.diagnostic);
      else if (el.dataset.lessonStep) ctx.goLessonStep(Number(el.dataset.lessonStep));
      else if (el.dataset.pageLink) ctx.navigate(el.dataset.pageLink);
      else if (el.dataset.subject) await ctx.openSubjectHub(el.dataset.subject);
      else if (el.dataset.hubAction) {
        const subjectId = ctx.selectedSubject;
        const action = el.dataset.hubAction;
        if (action === 'topics') { ctx.navigate('subjects'); ctx.renderTopics(); }
        else if (action === 'course') ctx.navigate('course');
        else if (action === 'year') ctx.startOfficialYearPractice(subjectId, Number(el.dataset.hubYear));
        else if (action === 'weak') ctx.startWeakPractice('', subjectId);
        else if (action === 'errors') {
          // Open at once; the journal itself loads only the banks its mistakes come from.
          ctx.navigate('errors');
          $('#log-subject').value = subjectId;
          ctx.renderErrorLog();
        }
        else if (action === 'exam') {
          ctx.navigate('practice');
          const mode = `officialExam${subjectId[0].toUpperCase()}${subjectId.slice(1)}`;
          $$('[data-mode]').find(button => button.dataset.mode === mode)?.click();
        }
        else if (action === 'cards') {
          if (subjectId === 'english' && !await ctx.ensureEnglishVocabularyContent()) return;
          ctx.navigate('cards'); ctx.cards.selectSubjectDeck(subjectId);
        }
        else if (action === 'vocab') {
          if (!await ctx.ensureEnglishVocabularyContent()) return;
          ctx.navigate('vocab');
        }
        else if (action === 'summaries') {
          const subjectTitle = ctx.getSubject(subjectId)?.title || '';
          ctx.navigate('summaries');
          const filter = $('#summary-filter');
          if (filter && subjectTitle) { filter.value = subjectTitle; ctx.renderSummaries(subjectTitle); }
        }
        else if (action === 'progress') {
          ctx.progressSubjectFilter = subjectId;
          if ($('#progress-subject')) $('#progress-subject').value = subjectId;
          if ($('#km-subject')) $('#km-subject').value = subjectId;
          ctx.navigate('insights');
        }
      }
      else if (el.dataset.page) {
        if (['cards', 'vocab', 'search'].includes(el.dataset.page) && !await ctx.ensureEnglishVocabularyContent()) return;
        // These screens used to wait for all 47 banks (~19 MB, >1 min on a slow phone) before opening.
        // Now the screen opens immediately and fills in as banks arrive (search re-runs itself on load).
        const page = el.dataset.page;
        ctx.navigate(page);
        if (page === 'search' || page === 'diagnostics') void ctx.ensureAllOfficialContent().then(ok => { if (ok && page === 'diagnostics' && $('#page-diagnostics')?.classList.contains('active')) ctx.renderDiagnosticCenter(); });
      }
      else if (el.dataset.openQuestion) {
        if (!await ctx.ensureAllOfficialContent()) return;
        const q = ctx.questionById(el.dataset.openQuestion); if (!q) return;
        ctx.selectedSubject = q.subjectId; ctx.setMode('learn');
        if (hasPurpose(q, 'practice')) {
          ctx.startPractice(q.subjectId, q.topic);
          // Put the mistake first: it used to open as «Завдання 61» with a ¾-full progress bar.
          const found = ctx.questionPool.find(x => x.id === q.id);
          ctx.questionPool = [found || {...q, subjectId: q.subjectId}, ...ctx.questionPool.filter(x => x.id !== q.id)]; ctx.poolIndex = 0;
        } else {
          ctx.questionPool = [{...q, subjectId: q.subjectId}];
          ctx.poolIndex = 0;
          ctx.session = {mode: 'learn', answered: 0, correct: 0, picks: {}, started: Date.now(), finite: true};
        }
        ctx.showQuestion(); ctx.requestReveal(); ctx.navigate('practice');
      }
      else if (el.hasAttribute('data-open-card-search')) {
        if (!await ctx.ensureEnglishVocabularyContent()) return;
        const card = ctx.allFlashcards().find(item => item.flashId === el.dataset.openCardSearch);
        ctx.navigate('cards');
        if (card) ctx.cards.setSearchCard(card);
      }
      else if (el.dataset.practiceTopic) { const t = ctx.topicById(el.dataset.practiceTopic); if (!t || !await ctx.ensureSubjectContent(t.subjectId, t.id)) return; ctx.lessonView = null; ctx.setMode('learn'); ctx.startPractice(t.subjectId, t.id); ctx.navigate('practice'); }
      else if (el.dataset.extraPracticeTopic) { const t = ctx.topicById(el.dataset.extraPracticeTopic); if (!t || !await ctx.ensureSubjectContent(t.subjectId, t.id)) return; ctx.lessonView = null; ctx.setMode('learn'); ctx.startPractice(t.subjectId, t.id, 'learn', true); ctx.navigate('practice'); }
    });
    $('#flag-question').addEventListener('click', ctx.toggleQuestionReport);
    // The task comes first on the practice page; the mock library sits below it.
    document.addEventListener('click', event => {
      const link = event.target.closest('[data-scroll-to]');
      if (!link) return;
      const target = document.getElementById(link.dataset.scrollTo);
      if (!target) return;
      target.scrollIntoView({behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth', block: 'start'});
      target.setAttribute('tabindex', '-1'); target.focus({preventScroll: true});
    });
    $('#save-question').addEventListener('click', () => {
      if (!ctx.currentQuestion) return;
      const saved = ctx.state.bookmarks.includes(ctx.currentQuestion.id);
      ctx.state.bookmarks = saved ? ctx.state.bookmarks.filter(id => id !== ctx.currentQuestion.id) : [...ctx.state.bookmarks, ctx.currentQuestion.id].slice(-500);
      ctx.saveState();
      const nowSaved = ctx.state.bookmarks.includes(ctx.currentQuestion.id);
      $('#save-question').classList.toggle('saved', nowSaved);
      $('#save-question').setAttribute('aria-pressed', String(nowSaved));
      $('#save-question').setAttribute('aria-label', nowSaved ? 'Прибрати завдання з обраного' : 'Зберегти завдання до обраного');
      $('#save-question').innerHTML = `${nowSaved ? '★' : '☆'} <span>${nowSaved ? 'Збережено' : 'Зберегти'}</span>`;
      showToast(nowSaved ? 'Завдання збережено в обраному' : 'Завдання прибрано з обраного');
    });
    // Delegated: exam-library cards are re-rendered by the subject filter.
    document.addEventListener('click', async event => {
      const b = event.target.closest?.('[data-mode]');
      if (!b || b.disabled) return;
      const mode = b.dataset.mode;
      const requestToken = ++ctx.practiceRequest;
      const stale = () => requestToken !== ctx.practiceRequest;
      // Opening a variant can take seconds on a slow phone (bank + mock files): show that the tap registered.
      b.classList.add('is-loading'); b.setAttribute('aria-busy', 'true');
      const unbusy = () => { b.classList.remove('is-loading'); b.removeAttribute('aria-busy'); };
      const busyTimer = setTimeout(unbusy, 20000);
      try {
        const examSubject = mode.startsWith('officialExam') ? mode.slice('officialExam'.length).toLowerCase() : (mode.startsWith('mockMath') ? 'math' : mode.startsWith('mockEnglish') ? 'english' : mode.startsWith('mockUkrainian') ? 'ukrainian' : mode.startsWith('mockHistory') ? 'history' : null);
        if (ctx.pilotRequested && examSubject && !isPilotSubjectInScope(examSubject)) { showToast('У пілоті доступний лише предмет математика.'); return; }
        if (!await ctx.ensureSubjectContent(examSubject || ctx.selectedSubject) || stale()) return;
        if ((mode.startsWith('mockMath') || mode.startsWith('mockEnglish') || mode.startsWith('mockUkrainian') || mode.startsWith('mockHistory'))) {
          const subject = examSubject || ctx.selectedSubject;
          if (ctx.content.ensureVektor1Mocks) await ctx.content.ensureVektor1Mocks(subject);
          if (ctx.content.ensureGeminiPack2Mocks) await ctx.content.ensureGeminiPack2Mocks(subject);
          if (stale()) return;
        }
        if (examSubject === 'math' && ctx.content.ensureOfficialMathLoaded) {
          try { await ctx.content.ensureOfficialMathLoaded(2026); }
          catch (error) { console.error('Не вдалося завантажити банк математики НМТ-2026', error); showToast('Не вдалося завантажити банк математики. Перевір з’єднання й спробуй ще раз.'); return; }
        }
        const officialYear = mode.startsWith('officialMath') ? Number(mode.slice('officialMath'.length)) : null;
        if (officialYear && ctx.content.ensureOfficialMathLoaded) {
          try { await ctx.content.ensureOfficialMathLoaded(officialYear); }
          catch (error) { console.error('Не вдалося завантажити офіційний математичний банк', error); showToast('Не вдалося завантажити завдання. Перевір з’єднання й спробуй ще раз.'); return; }
        }
      } finally {
        clearTimeout(busyTimer);
        unbusy();
      }
      if (stale()) return;
      ctx.setMode(mode);
      if (mode === 'exam') ctx.startExam();
      else if (/^mock(Math|English|Ukrainian|History)\d+$/.test(mode) || mode === 'officialMath2026' || mode === 'officialMath2024' || mode === 'officialMath2023' || mode.startsWith('officialExam')) {
        ctx.pendingExamType = mode;
        const dialog = $('#exam-mode-dialog');
        // Name the chosen variant: the sheet alone did not say which of 30 cards was pressed.
        const variant = $('#exam-mode-variant');
        if (variant) {
          const title = b.querySelector('.exam-card-title')?.textContent.trim() || '';
          const meta = b.querySelector('.exam-card-meta')?.textContent.trim() || '';
          variant.textContent = [title, meta].filter(Boolean).join(' · ');
          variant.hidden = !title;
        }
        if (dialog?.showModal) dialog.showModal(); else ctx.startExam(mode, 'exam');
      }
      else ctx.startPractice(ctx.selectedSubject, null, mode);
    });
    $('#today-date').innerHTML = `<span aria-hidden="true">◷</span> ${new Date().toLocaleDateString('uk-UA', {weekday: 'short', day: 'numeric', month: 'numeric'})}`;
    ctx.renderCards(); ctx.renderSummaries(); ctx.renderPlanner(); ctx.renderSearch();
    if (ctx.sessionClock !== null) clearInterval(ctx.sessionClock);
    ctx.sessionClock = setInterval(() => {
      if (ctx.session.finished) { ctx.updateExamPill(); return; } // the result screen shows the final time, the clock stops
      const elapsed = Math.floor((Date.now() - ctx.session.started) / 1000);
      if ((ctx.session.mode === 'topicQuiz' && ctx.session.timerSeconds > 0) || (ctx.session.mode === 'exam' && !ctx.session.assisted && (ctx.session.examType.startsWith('officialMath') || ctx.session.examType.startsWith('officialExam') || ctx.session.examType.startsWith('mockMath') || ctx.session.examType.startsWith('mockEnglish') || ctx.session.examType.startsWith('mockUkrainian') || ctx.session.examType.startsWith('mockHistory') || ctx.session.examType.startsWith('generated-')) && !ctx.session.finished)) {
        const limit = ctx.session.timerSeconds || 60 * 60;
        const remain = Math.max(0, limit - elapsed);
        $('#session-time').textContent = `${String(Math.floor(remain / 60)).padStart(2, '0')}:${String(remain % 60).padStart(2, '0')}`;
        // Time is up: keep the answer the learner had picked but not yet saved.
        if (!remain) { if (ctx.session.mode === 'exam') { ctx.saveCurrentExamSelection(); ctx.finishExam(); } else ctx.finishPracticeCollection(); }
      } else $('#session-time').textContent = `${String(Math.floor(elapsed / 60)).padStart(2, '0')}:${String(elapsed % 60).padStart(2, '0')}`;
      ctx.updateExamPill();
    }, 1000);
    window.addEventListener('pagehide', () => {
      if (ctx.sessionClock !== null) clearInterval(ctx.sessionClock);
      ctx.sessionClock = null;
    }, {once: true});
  }

  return {bindEventsE};
}
