// Extracted from app.js (task 66, stage 3). Shared app state and helpers come through `ctx`
// (live getters/setters defined in app.js), so behaviour is unchanged.
import {$, escapeHTML, resultRing, showToast} from './dom.js';
import {questionCounterLabel} from './practice_labels.js';
import {hasPurpose, countUk, FORMS, scoreAnswer, responseDisplay} from './model.js';

export function createPracticeFlow(ctx) {
  function showQuestion() {
    const item = ctx.questionPool[ctx.poolIndex];
    if (!item) return;
    ctx.currentQuestion = item;
    ctx.session.helpUsed = false;
    document.dispatchEvent(new CustomEvent('vektor:question', {detail:{question:{...item, topicTitle: item.topicTitle || ctx.topicById(item.topic)?.title || ctx.getSubject(item.subjectId)?.title || ''}, exam:ctx.session.mode==='exam' && !ctx.session.assisted}}));
    ctx.selectedAnswer = ctx.session.mode === 'exam' ? (ctx.session.picks?.[item.id]?.response ?? null) : null;
    ctx.questionClock = Date.now();
    $('#question-prompt').dataset.questionId = item.id;
    ctx.session.answerSubmitted = false;
    const subject = ctx.getSubject(item.subjectId);
    const topic = ctx.topicById(item.topic);
    $('#question-count').textContent = questionCounterLabel({index: ctx.poolIndex, total: ctx.questionPool.length, finite: ctx.session.mode === 'exam' || Boolean(ctx.session.finite), mode: ctx.session.mode, flashcard: ctx.session.mode === 'flashcards'});
    // A finished result screen hides these; every new question brings them back.
    $('#save-question').hidden = false; $('#save-question').disabled = false;
    $('#flag-question').hidden = false; $('#flag-question').disabled = false;
    $('#question-subject').textContent = subject?.title || '';
    const topicLabel = (typeof item.topic_title === 'string' && item.topic_title.length <= 70 ? item.topic_title : '') || topic?.title || (/[а-яіїєґ]/i.test(String(ctx.currentQuestion.topic || '')) ? String(ctx.currentQuestion.topic) : ctx.EXAM_SUBJECT_LABELS[ctx.currentQuestion.subjectId] || 'Завдання');
    $('#question-topic').textContent = topicLabel.toLocaleUpperCase('uk-UA');
    $('#question-prompt').textContent = item.prompt;
    const flashcard = ctx.session.mode === 'flashcards';
    $('#answer-list').hidden = flashcard;
    const saved = ctx.state.bookmarks.includes(item.id);
    $('#save-question').classList.toggle('saved', saved);
    $('#save-question').setAttribute('aria-pressed', String(saved));
    $('#save-question').setAttribute('aria-label', saved ? 'Прибрати завдання з обраного' : 'Зберегти завдання до обраного');
    $('#save-question').innerHTML = `${saved ? '★' : '☆'} <span>${saved ? 'Збережено' : 'Зберегти'}</span>`;
    $('#question-progress').style.removeProperty('width');
    $('#question-progress').style.setProperty('--progress', String(Math.min(1, (ctx.poolIndex + 1) / ctx.questionPool.length)));
    $('.question-panel')?.classList.remove('answer-correct-motion', 'answer-wrong-motion');
    renderQuestionResponse(item);
    $('#question-hint')?.remove();
    syncReportButton(item);
    const strictExam = ctx.session.mode === 'exam' && !ctx.session.assisted;
    const workpad = $('#question-workpad');
    workpad.hidden = !strictExam && item.subjectId !== 'math';
    if (strictExam && item.subjectId === 'math') workpad.open = true;
    const strictRef = $('#exam-strict-ref');
    if (strictRef) strictRef.hidden = item.subjectId !== 'math';
    const refToggle = $('#reference-toggle');
    if (refToggle) refToggle.hidden = strictExam;
    const workpadText = $('#question-workpad-text');
    workpadText.value = ctx.state.questionNotes?.[item.id] || '';
    workpadText.oninput = () => {
      ctx.state.questionNotes ||= {};
      if (!workpadText.value) delete ctx.state.questionNotes[item.id];
      else {
        delete ctx.state.questionNotes[item.id];
        ctx.state.questionNotes[item.id] = workpadText.value.slice(0, 4000);
      }
      ctx.saveState();
    };
    const feedback = $('#answer-feedback');
    feedback.hidden = true; feedback.className = 'answer-feedback';
    const responseReady = ctx.responseIsComplete(item, ctx.selectedAnswer);
    $('#submit-answer').hidden = false; $('#submit-answer').disabled = flashcard ? false : !responseReady;
    $('#submit-answer').innerHTML = flashcard ? 'Показати відповідь <span aria-hidden="true">→</span>' : strictExam ? 'Зберегти відповідь <span aria-hidden="true">→</span>' : 'Перевірити відповідь <span aria-hidden="true">→</span>';
    // On a strict exam there is no help at all: hide the hint instead of showing a dead button.
    $('#hint-button').hidden = strictExam;
    $('#hint-button').disabled = strictExam;
    $('#next-question').hidden = ctx.session.mode !== 'exam';
    $('#next-question').textContent = flashcard ? 'Наступна картка →' : (ctx.session.mode === 'exam' && ctx.poolIndex === ctx.questionPool.length - 1 ? 'Завершити варіант →' : ctx.session.mode === 'exam' ? 'Пропустити →' : 'Наступне завдання →');
    updateSessionPanel();
    ctx.updateExamQuestionNav();
  }

  function updateSessionPanel() {
    // A finite set (exam, topic test, mistakes) shows «N / total»; an open-ended practice queue shows just N.
    const finite = ctx.session.mode === 'exam' || ctx.session.finite || ctx.questionPool.length <= 30;
    $('#session-answered').textContent = finite ? `${ctx.session.answered} / ${ctx.questionPool.length}` : String(ctx.session.answered);
    $('#session-correct').textContent = ctx.session.mode === 'flashcards' || (ctx.session.mode === 'exam' && !ctx.session.finished) ? '—' : String(ctx.session.correct);
  }

  function renderQuestionResponse(item) { return ctx.questionResponseRenderer.renderQuestionResponse(item); }

  function openQuestionImage(svg, alt, trigger) {
    if (!svg) return;
    const dialog = $('#figure-zoom-dialog');
    const figure = $('#figure-zoom-content');
    const caption = $('#figure-zoom-caption');
    figure.querySelector('svg')?.remove();
    figure.insertAdjacentHTML('afterbegin', svg);
    caption.textContent = alt;
    const close = $('#figure-zoom-close');
    dialog.__returnFocusTarget = trigger;
    dialog.onclose = () => {
      const target = dialog.__returnFocusTarget;
      dialog.dataset.closeEventSeen = 'yes';
      if (target?.isConnected) setTimeout(() => {
        target.focus({preventScroll: true});
        dialog.dataset.focusRestoreSucceeded = String(document.activeElement === target);
      }, 120);
    };
    close.onclick = () => dialog.close();
    dialog.showModal();
    close.focus();
  }

  function nextQuestion() {
    if (ctx.session.mode === 'exam' && !ctx.session.finished) ctx.saveCurrentExamSelection();
    if (ctx.session.mode === 'zeroRoute' && !ctx.session.finished) {
      if (ctx.session.routeStage === 'base' && ctx.session.correctStreak >= 3) { ctx.startZeroRouteQuestions('check'); return; }
      if (ctx.session.routeStage === 'base' && ctx.poolIndex >= ctx.questionPool.length - 1) {
        const route = ctx.state.zeroRoute;
        const topicQuestions = ctx.allQuestions().filter(q => q.topic === route?.topicId && q.source !== 'ucocyao-nmt-2026-math-demo' && hasPurpose(q, 'practice') && !hasPurpose(q, 'exam') && !hasPurpose(q, 'lesson_check') && (q.type || 'single_choice') === 'single_choice' && !route.baseSeen.includes(q.id));
        const next = topicQuestions.find(q => q.id.startsWith('gen.')) || topicQuestions[0];
        if (next && route.baseSeen.length < 8) { ctx.questionPool.push({...next, subjectId: ctx.topicById(route.topicId).subjectId}); route.baseSeen.push(next.id); ctx.saveState(); }
        else { ctx.startZeroRouteQuestions('check'); return; }
      } else if (ctx.session.routeStage === 'check' && ctx.poolIndex >= ctx.questionPool.length - 1) { ctx.finishZeroRoute(); return; }
    }
    if (ctx.session.mode === 'weakOnly' && !ctx.session.routeTopicId && !ctx.session.finished) {
      const current = ctx.questionPool[ctx.poolIndex];
      const skillOf = q => q?.skills?.[0] || q?.topic;
      const currentSkill = skillOf(current);
      const nextSame = ctx.questionPool.slice(ctx.poolIndex + 1).some(q => skillOf(q) === currentSkill);
      if (ctx.session.topicStreak >= 3 && nextSame) {
        let nextIndex = ctx.poolIndex + 1;
        while (skillOf(ctx.questionPool[nextIndex]) === currentSkill) nextIndex++;
        ctx.poolIndex = nextIndex - 1;
      } else if (ctx.session.topicStreak < 3 && !nextSame && ctx.poolIndex >= ctx.questionPool.length - 1) {
        const seen = new Set(ctx.questionPool.map(q => q.id));
        const retry = ctx.allQuestions().find(q => skillOf(q) === currentSkill && q.source !== 'ucocyao-nmt-2026-math-demo' && hasPurpose(q, 'practice') && !hasPurpose(q, 'exam') && !hasPurpose(q, 'lesson_check') && !seen.has(q.id) && (q.type || 'single_choice') === 'single_choice');
        if (retry && ctx.session.answered < 15) ctx.questionPool.push({...retry, subjectId: ctx.topicById(retry.topic)?.subjectId});
      }
      if (ctx.session.answered >= 15) { finishPracticeCollection(); return; }
    }
    if (ctx.session.mode === 'exam' && ctx.session.finished) {
      // «Пройти ще раз» repeats the same set in the same mode.
      const generated = /^generated-(\w+)-(\d+)$/.exec(ctx.session.examType);
      if (generated) ctx.startGeneratedExam(generated[1], Number(generated[2]));
      else ctx.startExam(ctx.session.examType, ctx.session.assisted ? 'teacher' : 'exam');
    }
    else if (ctx.session.mode === 'topicQuiz' && ctx.session.finished) ctx.startTopicTest();
    else if (ctx.session.finished && ctx.session.mode === 'weakOnly') { ctx.navigate('home'); return; }
    else if (ctx.session.finished) ctx.startPractice(ctx.selectedSubject, null, ctx.session.mode);
    else if (ctx.session.mode === 'exam' && ctx.poolIndex >= ctx.questionPool.length - 1) {
      const unanswered = ctx.questionPool.filter(item => !ctx.session.picks?.[item.id]).length;
      if (unanswered) { void ctx.askConfirm(`Без відповіді ${countUk(unanswered, FORMS.task)}. Завершити варіант?`, {ok: 'Завершити', cancel: 'Повернутися'}).then(yes => { if (yes) ctx.finishExam(); }); return; }
      ctx.finishExam();
    }
    else if (ctx.session.finite && ctx.poolIndex >= ctx.questionPool.length - 1) finishPracticeCollection();
    else { ctx.poolIndex = ctx.session.finite ? ctx.poolIndex + 1 : (ctx.poolIndex + 1) % ctx.questionPool.length; if (ctx.session.mode === 'exam') ctx.saveExamDraft(); showQuestion(); }
    // The pressed button is hidden for a new question: keep keyboard focus on the question text, not on <body>.
    if ($('#next-question').hidden) { const prompt = $('#question-prompt'); prompt.tabIndex = -1; prompt.focus({preventScroll: true}); }
  }

  /** Result screens replace the question: drop the last task's figure, draft pad and per-task buttons. */
  function showResultChrome() {
    $('#question-count').textContent = 'Підсумок';
    $('#question-stimulus').hidden = true;
    $('#question-workpad').hidden = true;
    $('#question-workpad').open = false;
    $('#save-question').hidden = true;
    $('#flag-question').hidden = true;
    $('#hint-button').hidden = true;
    $('#question-hint')?.remove();
    $('.offline-assistant')?.setAttribute('hidden', '');
  }

  function finishPracticeCollection() {
    if (ctx.session.collectionFinished) return;
    ctx.session.collectionFinished = true;
    showResultChrome();
    const total = ctx.session.answered;
    const score = ctx.session.correct;
    $('#question-topic').textContent = ctx.session.mode === 'flashcards' ? 'КАРТКИ ПЕРЕГЛЯНУТО' : 'ДОБІРКУ ЗАВЕРШЕНО';
    $('#question-prompt').textContent = ctx.session.mode === 'flashcards' ? `Переглянуто карток: ${total}` : `Правильно: ${score} із ${total}`;
    $('#answer-list').innerHTML = '';
    const feedback = $('#answer-feedback');
    ctx.session.finished = true;
    feedback.hidden = false;
    feedback.className = 'answer-feedback';
    if (ctx.session.mode === 'topicQuiz') {
      const previousAttempts = ctx.state.attempts.filter(attempt => Number(attempt.timestamp) < ctx.session.started);
      const byTopic = new Map();
      ctx.quizResults = ctx.questionPool.map(item => {
        const pick = ctx.session.picks[item.id];
        const response = pick?.response ?? pick?.answer;
        const result = pick ? scoreAnswer(item, response) : {score: 0, max: item.max_score || 1, correct: false};
        const correct = result.correct;
        const group = byTopic.get(item.topic) || {correct: 0, total: 0};
        group.total++; if (correct) group.correct++;
        byTopic.set(item.topic, group);
        if (pick) ctx.recordAnswer(item, item.subjectId, correct, pick.seconds || 1, {chosen: response, response, score: result.score, max: result.max, chosenText: responseDisplay(item, response), mode: 'topicQuiz'});
        return {item, pick, response, result, correct};
      });
      ctx.session.correct = ctx.quizResults.filter(x => x.correct).length;
      const earned = ctx.quizResults.reduce((sum, row) => sum + row.result.score, 0);
      const available = ctx.quizResults.reduce((sum, row) => sum + row.result.max, 0);
      ctx.saveState();
      $('#question-topic').textContent = 'РЕЗУЛЬТАТ ТЕСТУ';
      $('#question-prompt').textContent = `Бал: ${earned} із ${available} · повністю правильно: ${ctx.session.correct} із ${ctx.questionPool.length}`;
      $('#answer-list').innerHTML = '';
      const breakdown = [...byTopic].map(([id, g]) => `<li>${escapeHTML(ctx.topicById(id)?.title || id)} — ${g.correct}/${g.total}</li>`).join('');
      const errors = ctx.quizResults.filter(x => !x.correct);
      feedback.innerHTML = `${resultRing(earned, available, 'Тест за темою')}${ctx.masteryDeltaMarkup([...byTopic.keys()], ctx.session.started)}<h3>Результат за темами</h3><ul>${breakdown}</ul><h3>Пояснення помилок</h3>${ctx.quizResults.map(({item, pick, response, result, correct}) => correct ? `<details><summary>✓ ${escapeHTML(ctx.topicById(item.topic)?.title || '')}: ${escapeHTML(item.prompt)} — ${result.score}/${result.max}</summary>${ctx.detailedMarkup(item)}</details>` : ctx.errorReviewMarkup(item, pick ? response : null, result.score, result.max, previousAttempts)).join('')}<button class="subtle-button" id="retry-topic-errors" ${errors.length ? '' : 'disabled'}>Повторити помилки цього тесту (${errors.length})</button>`;
      feedback.querySelector('#retry-topic-errors')?.addEventListener('click', () => {
        ctx.questionPool = errors.map(x => ({...x.item, subjectId: x.item.subjectId}));
        ctx.session = {mode: 'mistakes', answered: 0, correct: 0, picks: {}, started: Date.now(), finite: true};
        ctx.poolIndex = 0; showQuestion();
      });
      feedback.querySelectorAll('[data-open-lesson]').forEach(button => button.addEventListener('click', () => ctx.openLesson(button.dataset.openLesson)));
    } else if (ctx.session.mode === 'flashcards') {
      feedback.textContent = 'Спробуй пригадати відповідь, перш ніж відкрити пояснення.';
    } else {
      const rows = ctx.questionPool.map(item => {
        const pick = ctx.session.picks?.[item.id];
        const response = pick?.response ?? pick?.answer ?? null;
        const result = pick ? scoreAnswer(item, response) : {score: 0, max: item.max_score || 1, correct: false};
        return {item, pick, response, result};
      });
      const earned = rows.reduce((sum, row) => sum + row.result.score, 0);
      const max = rows.reduce((sum, row) => sum + row.result.max, 0);
      const wrong = rows.filter(row => !row.result.correct);
      const previousAttempts = ctx.state.attempts.filter(attempt => Number(attempt.timestamp) < ctx.session.started);
      feedback.innerHTML = `<b>${ctx.session.mode === 'mistakes' ? 'Повторення завершено.' : 'Добірку завершено.'} Набрано ${earned} із ${max} балів.</b><p>Минулі помилки й підказки — це спостереження, а не діагноз.</p><h3>Пояснення помилок</h3>${wrong.length ? wrong.map(({item, pick, response, result}) => ctx.errorReviewMarkup(item, pick ? response : null, result.score, result.max, previousAttempts)).join('') : '<p>У цій добірці немає помилок, які потрібно розбирати.</p>'}<button class="subtle-button" id="retry-session-errors" ${wrong.length ? '' : 'disabled'}>Пройти лише помилки цієї добірки (${wrong.length})</button>`;
      feedback.querySelector('#retry-session-errors')?.addEventListener('click', () => {
        ctx.questionPool = wrong.map(row => ({...row.item}));
        ctx.session = {mode: 'mistakes', answered: 0, correct: 0, picks: {}, started: Date.now(), finite: true};
        ctx.poolIndex = 0; showQuestion();
      });
      feedback.querySelectorAll('[data-open-lesson]').forEach(button => button.addEventListener('click', () => ctx.openLesson(button.dataset.openLesson)));
    }
    $('#submit-answer').hidden = true;
    $('#next-question').hidden = false;
    $('#next-question').textContent = ctx.session.mode === 'weakOnly' ? 'Повернутися на сьогодні' : 'Пройти добірку ще раз ↻';
    $('#question-progress').style.setProperty('--progress', '1');
    updateSessionPanel();
  }

  function showHint() {
    if (!ctx.currentQuestion || (ctx.session.mode === 'exam' && !ctx.session.assisted)) return;
    ctx.session.helpUsed = true;
    // A persistent block: a toast disappears before a learner can use it.
    let box = $('#question-hint');
    if (!box) {
      box = document.createElement('p');
      box.id = 'question-hint'; box.className = 'question-hint'; box.setAttribute('role', 'note');
      $('#answer-list').after(box);
    }
    box.innerHTML = `<b>Підказка.</b> ${escapeHTML(ctx.currentQuestion.hint || 'Розділи задачу на кроки й перевір кожен крок.')}`;

  }

  function toggleQuestionReport() {
    const existing = $('#question-report');
    if (existing) { existing.remove(); $('#flag-question').focus(); return; }
    if (!ctx.currentQuestion) return;
    const form = document.createElement('form');
    form.id = 'question-report'; form.className = 'question-report';
    form.innerHTML = `<fieldset><legend>Що не так із завданням?</legend>${ctx.REPORT_TYPES.map(([id, label], i) => `<label class="chip"><input type="radio" name="report-type" value="${id}" ${i === 0 ? 'checked' : ''}>${label}</label>`).join('')}</fieldset><label>Коментар (необов’язково)<textarea name="comment" maxlength="600" placeholder="Наприклад: правильна відповідь має бути Б, бо…"></textarea></label><div class="report-actions"><button class="primary-button" type="submit">Зберегти позначку</button><button class="text-button" type="button" data-report-cancel>Скасувати</button><small class="muted">Позначка зберігається на цьому пристрої й потрапляє в резервну копію (Налаштування → Дані), яку можна надіслати автору.</small></div>`;
    $('#page-practice .question-top').after(form);
    form.querySelector('input').focus();
    form.querySelector('[data-report-cancel]').addEventListener('click', toggleQuestionReport);
    form.addEventListener('submit', event => {
      event.preventDefault();
      const data = new FormData(form);
      ctx.state.questionReports = [...(ctx.state.questionReports || []), {questionId: ctx.currentQuestion.id, type: String(data.get('report-type') || 'other'), comment: String(data.get('comment') || '').trim().slice(0, 600), contentVersion: ctx.content.content_version || 'unknown', at: Date.now()}].slice(-300);
      ctx.saveState();
      form.remove();
      $('#flag-question').setAttribute('aria-pressed', 'true');
      $('#flag-question').innerHTML = '⚑ <span>Позначено</span>';
      showToast('Дякуємо! Позначку збережено.');
    });
  }

  function syncReportButton(item) {
    $('#question-report')?.remove();
    const reported = (ctx.state.questionReports || []).some(row => row.questionId === item?.id);
    $('#flag-question').setAttribute('aria-pressed', String(reported));
    $('#flag-question').innerHTML = reported ? '⚑ <span>Позначено</span>' : '⚑ <span>Повідомити про помилку</span>';
  }

  return {showQuestion, updateSessionPanel, renderQuestionResponse, openQuestionImage, nextQuestion, showResultChrome, finishPracticeCollection, showHint, toggleQuestionReport, syncReportButton};
}
