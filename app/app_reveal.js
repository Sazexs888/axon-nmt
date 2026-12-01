// Extracted from app.js (task 66, stage 3). Shared app state and helpers come through `ctx`
// (live getters/setters defined in app.js), so behaviour is unchanged.
import {$, escapeHTML, $$, escapeAttr} from './dom.js';
import {explanationText, scoreAnswer, responseDisplay, wrongChoiceReason, correctAnswerDisplay, planDiagnostic, openHypothesis, applyAttempt, misconceptionForResponse, countedSeconds} from './model.js';
import {shortExplanation, nextAfterAnswerLabel} from './practice_labels.js';

export function createRevealFlow(ctx) {
  async function persistAttempt(attempt) {
    if (!ctx.attemptStore) {
      ctx.state.attempts = ctx.state.attempts.slice(0, 200);
      return;
    }
    try { await ctx.attemptStore.put(attempt); ctx.stateChannel?.postMessage({type: 'state'}); }
    catch (error) {
      console.warn('Повну історію не вдалося записати в IndexedDB', error);
      ctx.attemptStore.close(); ctx.attemptStore = null; ctx.attemptStorageMode = 'limited';
      ctx.state.attempts = ctx.state.attempts.slice(0, 200); ctx.saveState(); ctx.renderAttemptStorageStatus();
    }
  }

  /**
   * Store one observation. Only learning facts are kept: topic, question, chosen option,
   * correctness, time and mode — no personal data. Returns the stored attempt.
   */
  function recordAnswer(question, subjectId, correct, seconds, {chosen = null, response = chosen, score = null, max = null, chosenText = null, mode = ctx.session.mode, hypothesis = null, assisted = false} = {}) {
    const questionSkills = [...(question.skills || ctx.content.math_question_skills?.[question.id] || [])];
    // Same rule as replayAttempts(): a reload must not change the estimate.
    const known = id => ctx.state.mastery[id] ? {...ctx.state.mastery[id]} : {p: ctx.getMastery({id}).p, n: ctx.getMastery({id}).n};
    const scratch = {[question.topic]: known(question.topic)};
    for (const skillId of questionSkills) scratch[skillId] = known(skillId);
    applyAttempt(scratch, {topic: question.topic, skills: questionSkills, correct, assisted}, ctx.bkt);
    Object.assign(ctx.state.mastery, scratch);
    const timestamp = Date.now();
    const resolvedText = chosenText ?? (Number.isInteger(chosen) ? question.choices?.[chosen] : Array.isArray(response) ? response.join(', ') : response && typeof response === 'object' ? JSON.stringify(response) : response == null ? null : String(response));
    const misconceptionId = !correct ? misconceptionForResponse(question, chosen ?? response) : '';
    const attempt = {id: `a${timestamp.toString(36)}${Math.random().toString(36).slice(2, 6)}`, participantId: ctx.state.participantId, topic: question.topic, question: question.id, subject: subjectId, skills: questionSkills, chosen, response, score, max, chosenText: resolvedText, contentVersion: ctx.content.content_version || 'unknown', correct, assisted: Boolean(assisted), selfScore: assisted ? 0 : (correct ? 1 : 0), errorType: correct ? 'Правильно' : question.error, errorTypeId: correct ? '' : (question.error_type || ''), misconceptionId, seconds, mode, timestamp};
    if (hypothesis) attempt.hypothesis = hypothesis;
    ctx.state.attempts.unshift(attempt);
    ctx.queuePilotAttempt(attempt);
    if (!ctx.attemptStorageReady) ctx.pendingAttemptWrites.push(attempt);
    else if (ctx.attemptStore) void persistAttempt(attempt);
    else ctx.state.attempts = ctx.state.attempts.slice(0, 200);
    ctx.state.totalSeconds = Math.min(Number.MAX_SAFE_INTEGER, ctx.state.totalSeconds + countedSeconds(seconds));
    ctx.state.minutes = Math.floor(ctx.state.totalSeconds / 60);
    ctx.renderPilotStatus();
    return attempt;
  }

  /** Ask to show the question once the practice page is on screen (explicit starts only). */
  function requestReveal() {
    ctx.pendingReveal = true;
    setTimeout(() => { if (ctx.pendingReveal && $('#page-practice')?.classList.contains('active')) { ctx.pendingReveal = false; revealQuestion(); } }, 150);
  }

  /** Bring the question into view after a session starts (the library above it is long). */
  function revealQuestion() {
    requestAnimationFrame(() => {
      const panel = $('.question-panel');
      if (!panel) return;
      panel.scrollIntoView({block: 'start', behavior: matchMedia('(prefers-reduced-motion: reduce)').matches || ctx.state.reduceMotion ? 'auto' : 'smooth'});
      $('#question-prompt')?.focus?.({preventScroll: true});
    });
  }

  function revealAnswer() {
    if (!ctx.currentQuestion) return;
    if (ctx.session.mode === 'flashcards') {
      ctx.session.answered++;
      $('#submit-answer').hidden = true;
      $('#next-question').hidden = false;
      $('#next-question').textContent = ctx.poolIndex === ctx.questionPool.length - 1 ? 'Завершити картки →' : 'Наступна картка →';
      $('#hint-button').disabled = true;
      const feedback = $('#answer-feedback');
      feedback.hidden = false;
      feedback.className = 'answer-feedback';
      feedback.innerHTML = `<b>Відповідь:</b> ${escapeHTML(ctx.currentQuestion.choices[ctx.currentQuestion.answer])}<br>${escapeHTML(explanationText(ctx.currentQuestion))}`;
      ctx.updateSessionPanel();
      feedback.tabIndex = -1; feedback.focus({preventScroll: true});
      return;
    }
    if (ctx.session.answerSubmitted || ctx.selectedAnswer === null || $('#submit-answer').disabled) return;
    ctx.session.answerSubmitted = true;
    document.dispatchEvent(new CustomEvent('vektor:answer', {detail:{question:ctx.currentQuestion, selected:ctx.selectedAnswer, exam:ctx.session.mode==='exam' && !ctx.session.assisted}}));
    $$('.answer-option').forEach(b => { b.disabled = true; });
    $$('#answer-list input, #answer-list select, #answer-list button').forEach(control => { control.disabled = true; });
    $('#submit-answer').hidden = true;
    $('#next-question').hidden = false;
    const feedback = $('#answer-feedback');
    feedback.hidden = false;

    if (ctx.session.mode === 'exam' && !ctx.session.assisted) {
      // Exam mode: store the choice, reveal nothing until the variant is finished.
      const isNewResponse = !ctx.session.picks?.[ctx.currentQuestion.id];
      ctx.session.picks[ctx.currentQuestion.id] = {answer: ctx.selectedAnswer, response: ctx.selectedAnswer, seconds: Math.max(1, Math.round((Date.now() - ctx.questionClock) / 1000))};
      ctx.saveExamDraft();
      if (isNewResponse) ctx.session.answered++;
      feedback.className = 'answer-feedback';
      feedback.textContent = 'Відповідь збережена. Правильність і пояснення з’являться після завершення варіанта.';
      $('#next-question').textContent = ctx.poolIndex === ctx.questionPool.length - 1 ? 'Завершити варіант →' : 'Наступне завдання →';
      ctx.updateSessionPanel();
      ctx.updateExamQuestionNav();
      feedback.tabIndex = -1; feedback.focus({preventScroll: true});
      return;
    }

    if (ctx.session.mode === 'topicQuiz') {
      ctx.session.picks[ctx.currentQuestion.id] = {answer: ctx.selectedAnswer, response: ctx.selectedAnswer, seconds: Math.max(1, Math.round((Date.now() - ctx.questionClock) / 1000))};
      ctx.session.answered++;
      feedback.className = 'answer-feedback';
      feedback.textContent = 'Відповідь записана. Розбір буде після завершення тесту.';
      $('#next-question').textContent = ctx.poolIndex === ctx.questionPool.length - 1 ? 'Показати результат →' : 'Наступне завдання →';
      ctx.updateSessionPanel();
      $('#next-question').focus();
      return;
    }

    const result = scoreAnswer(ctx.currentQuestion, ctx.selectedAnswer);
    const correct = result.correct;
    $('.question-panel')?.classList.remove('answer-correct-motion', 'answer-wrong-motion');
    $('.question-panel')?.classList.add(correct ? 'answer-correct-motion' : 'answer-wrong-motion');
    const previousAttempts = [...ctx.state.attempts];
    ctx.playFeedbackSound(correct);
    if (!ctx.motionIsReduced() && ctx.state.sound && typeof navigator.vibrate === 'function') navigator.vibrate(8);
    ctx.session.picks ||= {};
    ctx.session.picks[ctx.currentQuestion.id] = {answer: ctx.selectedAnswer, response: ctx.selectedAnswer, score: result.score, max: result.max, seconds: Math.max(1, Math.round((Date.now() - ctx.questionClock) / 1000)), assisted: Boolean(ctx.session.helpUsed)};
    ctx.session.answered++; if (correct) ctx.session.correct++;
    if (ctx.session.mode === 'weakOnly' && !ctx.session.routeTopicId) {
      const skill = ctx.currentQuestion.skills?.[0] || ctx.currentQuestion.topic;
      if (ctx.session.streakSkill !== skill) { ctx.session.streakSkill = skill; ctx.session.topicStreak = 0; }
      ctx.session.topicStreak = correct ? ctx.session.topicStreak + 1 : 0;
    }
    if (ctx.session.mode === 'zeroRoute') {
      const route = ctx.state.zeroRoute;
      if (ctx.session.routeStage === 'base') {
        ctx.session.correctStreak = correct ? ctx.session.correctStreak + 1 : 0;
        route.baseCorrect = ctx.session.correctStreak;
      } else if (ctx.session.routeStage === 'check') {
        route.checkCorrect = (route.checkCorrect || 0) + Number(correct);
      }
      ctx.saveState();
    }
    const chosenText = responseDisplay(ctx.currentQuestion, ctx.selectedAnswer);
    const attempt = recordAnswer(ctx.currentQuestion, ctx.currentQuestion.subjectId, correct, ctx.session.picks[ctx.currentQuestion.id].seconds, {chosen: ctx.selectedAnswer, response: ctx.selectedAnswer, score: result.score, max: result.max, chosenText, mode: ctx.session.mode === 'weakOnly' ? 'learn' : ctx.session.mode, assisted: Boolean(ctx.session.helpUsed)});
    const followUp = correct ? '' : afterWrongAnswer(ctx.currentQuestion, attempt);
    ctx.state.sessions = Math.max(ctx.state.sessions, 1);
    ctx.saveState();
    if (['single_choice', 'cloze_choice', undefined].includes(ctx.currentQuestion.type)) $$('.answer-option').forEach(b => { const i = Number(b.dataset.answer); if (i === ctx.currentQuestion.answer) b.classList.add('correct'); else if (i === ctx.selectedAnswer && !correct) b.classList.add('incorrect'); });
    feedback.className = `answer-feedback${correct ? '' : ' wrong'}`;
    const assistanceLabel = ctx.session.helpUsed ? '<p class="privacy-note">Відповідь позначено як отриману з допомогою; вона не підвищує самостійну оцінку.</p>' : '';
    const selectedWrongReason = (() => {
      const specific = wrongChoiceReason(ctx.currentQuestion, ctx.selectedAnswer);
      if (specific) return specific;
      const subject = ctx.currentQuestion.subjectId;
      return subject === 'math' ? 'Схоже, помилка в обчисленні або у виборі правила.'
        : subject === 'ukrainian' ? 'Перевір написання й правило української мови.'
        : subject === 'history' ? 'Зістав відповідь із датою, подією та діячами в умові.'
        : subject === 'english' ? 'Знайди в тексті або реченні слова, які підтверджують правильний варіант.'
        : 'Перевір умову завдання та пояснення до вибраного варіанта.';
    })();
    feedback.innerHTML = correct
      ? `<b>Чудово, правильно.</b> ${escapeHTML(explanationText(ctx.currentQuestion))}${assistanceLabel}${ctx.detailedMarkup(ctx.currentQuestion)}`
      : `<b>${result.score ? `Частково правильно: ${result.score}/${result.max}.` : 'Розберімо помилку.'}</b>${assistanceLabel}<p>${escapeHTML(selectedWrongReason)}</p>${chosenText ? `<p class="feedback-yours"><b>Твоя відповідь:</b> ${escapeHTML(chosenText)}</p>` : ''}<p class="feedback-key"><b>Правильна відповідь:</b> ${escapeHTML(correctAnswerDisplay(ctx.currentQuestion))}</p>${explanationText(ctx.currentQuestion) ? `<p class="feedback-why">${escapeHTML(shortExplanation(explanationText(ctx.currentQuestion)))}</p>` : ''}${followUp}<details class="detailed-explanation"><summary>Детальніше · повний розбір і твої попередні помилки</summary>${ctx.errorReviewMarkup(ctx.currentQuestion, ctx.selectedAnswer, result.score, result.max, previousAttempts)}</details>`;
    $('#hint-button').hidden = true;
    // «Пропустити →» made no sense once the answer was checked (mock «З учителем»), and the last item of a finite set ends it.
    $('#next-question').textContent = nextAfterAnswerLabel({mode: ctx.session.mode, finite: Boolean(ctx.session.finite), isLast: ctx.poolIndex >= ctx.questionPool.length - 1});
    ctx.updateSessionPanel();
    ctx.refreshAfterAnswer();
    $('#answer-feedback').tabIndex = -1;
    $('#answer-feedback').focus({preventScroll: true});
    if (window.matchMedia('(max-width: 600px)').matches) {
      const nextStep = $('#answer-feedback [data-open-lesson], #answer-feedback [data-weak-topic]');
      const target = nextStep || $('#answer-feedback');
      const scroller = document.scrollingElement;
      if (scroller && target) {
        const rect = target.getBoundingClientRect();
        const previousBehavior = scroller.style.scrollBehavior;
        scroller.style.scrollBehavior = 'auto';
        scroller.scrollTop = Math.max(0, rect.top + scroller.scrollTop - (window.innerHeight * 0.44) + rect.height / 2);
        requestAnimationFrame(() => { scroller.style.scrollBehavior = previousBehavior; });
      }
    }
  }

  function lessonOrPracticeButton(topic, label = null) {
    if (!topic) return '';
    return topic.lesson
      ? `<button class="lesson-link" data-open-lesson="${escapeAttr(topic.id)}">${escapeHTML(label || `Урок «${topic.title}»`)} →</button>`
      : `<button class="lesson-link" data-practice-topic="${escapeAttr(topic.id)}">${escapeHTML(label || `Тренувати «${topic.title}»`)} →</button>`;
  }

  /**
   * After a wrong answer (practice or lesson check): open a hypothesis about a direct
   * prerequisite if a real question exists for it; otherwise give a plain recommendation.
   * Returns HTML for the feedback area.
   */
  function afterWrongAnswer(question, attempt) {
    const topic = ctx.topicById(question.topic);
    // Questions already have a matching card. Put it at the front of the due
    // queue after an error instead of creating a duplicate or falsifying BKT.
    const errorCardId = `question:${question.id}`;
    const previousCard = ctx.state.cardSchedule[errorCardId];
    ctx.state.cardSchedule[errorCardId] = {box: 1, dueAt: Date.now(), reviews: Number(previousCard?.reviews) || 0, lastRating: 'unknown'};
    const plan = planDiagnostic(question.topic, ctx.allTopics(), ctx.allQuestions(), ctx.state.attempts.filter(a => a.id !== attempt.id));
    if (plan.kind === 'diagnostic') {
      const {hypothesis, created} = openHypothesis(ctx.state.hypotheses, {topic: question.topic, prerequisite: plan.prerequisite.id, question: plan.question.id, triggerAttempt: attempt.id});
      if (created) ctx.state.hypotheses = [hypothesis, ...ctx.state.hypotheses].slice(0, 50);
      return `<div class="answer-next-step"><button class="primary-button" data-diagnostic="${escapeAttr(hypothesis.id)}">Перевірити базову тему →</button><details><summary>Чому цей крок</summary><p>Помилка у «${escapeHTML(topic?.title || 'темі')}» може бути пов’язана з «${escapeHTML(plan.prerequisite.title)}». Одна відповідь не доводить прогалину: потрібні дві різні перевірки.</p></details></div>`;
    }
    const advice = plan.kind === 'insufficient'
      ? `Тема спирається на «${escapeHTML(plan.prerequisites.map(t => t.title).join('», «'))}», але діагностичного завдання для неї ще немає — тож перевірку не починаємо й висновків не робимо. Повтори пояснення й типові помилки цієї теми.`
      : 'Повтори пояснення й типові помилки цієї теми, а потім спробуй схоже завдання.';
    return `<div class="answer-next-step">${topic?.lesson && !ctx.lessonView ? lessonOrPracticeButton(topic, 'Відкрити урок') : ''}<details><summary>Чому цей крок</summary><p>${advice}</p></details></div>`;
  }

  return {persistAttempt, recordAnswer, requestReveal, revealQuestion, revealAnswer, lessonOrPracticeButton, afterWrongAnswer};
}
