// Extracted from app.js (task 66, stage 3). Shared app state and helpers come through `ctx`
// (live getters/setters defined in app.js), so behaviour is unchanged.
import {showToast, $, escapeHTML, escapeAttr} from './dom.js';
import {LESSON_STEPS} from './views/lesson.js';
import {resolveHypothesis, hypothesisText, countUk, FORMS} from './model.js';

export function createScreenHelpers(ctx) {
  function openLesson(topicId, step = 0) {
    const topic = ctx.topicById(topicId);
    if (!topic?.lesson) { showToast('Для цієї теми уроку ще немає.'); return; }
    const safeStep = Math.max(0, Math.min(LESSON_STEPS.length - 1, Number(step) || 0));
    ctx.lessonView = {topicId, step: safeStep, visited: new Set([safeStep])};
    ctx.selectedSubject = topic.subjectId;
    ctx.navigate('lesson');
    ctx.renderLesson();
  }

  function goLessonStep(step) {
    if (!ctx.lessonView) return;
    ctx.lessonView.step = Math.max(0, Math.min(LESSON_STEPS.length - 1, step));
    if (ctx.state.zeroRoute?.topicId === ctx.lessonView.topicId && ctx.state.zeroRoute.stage === 'lesson') { ctx.state.zeroRoute.lessonStep = ctx.lessonView.step; ctx.saveState(); }
    ctx.lessonView.visited.add(ctx.lessonView.step);
    const fromTab = $('#lesson-steps').contains(document.activeElement);
    ctx.renderLesson();
    window.scrollTo({top: 0, behavior: ctx.state.reduceMotion ? 'auto' : 'smooth'});
    // Step tabs are re-rendered and «Далі» hides on the last step: keep keyboard focus on a live element.
    if (fromTab) $(`[data-lesson-step="${ctx.lessonView.step}"]`)?.focus({preventScroll: true});
    else if (!document.activeElement || document.activeElement === document.body || document.activeElement.hidden) {
      const heading = $('#lesson-body h2'); if (heading) { heading.tabIndex = -1; heading.focus({preventScroll: true}); }
    }
  }

  async function openDiagnostic(hypothesisId) {
    let hypothesis = ctx.state.hypotheses.find(h => h.id === hypothesisId);
    if (!hypothesis || hypothesis.status !== 'open') { showToast('Цю перевірку вже завершено.'); ctx.navigate('diagnostics'); return; }
    ctx.activeDiagnosticHypothesis = hypothesisId;
    const prereq = ctx.topicById(hypothesis.prerequisite);
    await ctx.ensureGeneratedMathContent?.();
    if (prereq?.subjectId) await ctx.ensureSubjectContent?.(prereq.subjectId);
    const checked = ctx.ensureNextProbe(hypothesis);
    if (checked !== hypothesis) { ctx.state.hypotheses = ctx.state.hypotheses.map(h => h.id === hypothesisId ? checked : h); ctx.saveState(); hypothesis = checked; }
    if (hypothesis.status !== 'open') { ctx.navigate('diagnostics'); showToast('Для цієї базової теми немає ще одного діагностичного завдання: даних недостатньо, висновку немає.'); return; }
    const question = ctx.questionById(hypothesis.question);
    if (!question) { showToast('Діагностичне завдання ще не завантажено.'); ctx.navigate('diagnostics'); return; }
    ctx.lessonView = null;
    const count = (hypothesis.evidence || []).length;
    ctx.navigate('diagnostic');
    $('#diagnostic-why').textContent = `Перевірка ${count + 1} із 2 для базової теми «${prereq?.title}». Висновку з однієї відповіді не буде. Якщо дві відповіді відрізнятимуться, система утримається від висновку.`;
    ctx.renderQuiz($('#diagnostic-quiz'), question, ({correct, chosen, seconds}) => {
      const attempt = ctx.recordAnswer(question, question.subjectId, correct, seconds, {chosen, mode: 'diagnostic', hypothesis: hypothesis.id});
      let resolved = resolveHypothesis(hypothesis, {question: question.id, correct, attemptId: attempt.id});
      if (resolved.status === 'open') resolved = ctx.ensureNextProbe(resolved); // no second task → explicit "insufficient", never a substitute
      ctx.state.hypotheses = ctx.state.hypotheses.map(h => h.id === hypothesis.id ? resolved : h);
      const saved = ctx.saveState();
      ctx.refreshAfterAnswer();
      ctx.renderDiagnosticCenter();
      const note = saved ? '' : '<p>Увага: браузер не зберіг результат — після перезавантаження його не буде.</p>';
      return `<div class="hypothesis-box"><span class="hypothesis-status ${resolved.status}">${escapeHTML(hypothesisText(resolved))}</span>${note}<div class="quiz-actions">${ctx.diagnosticNextStep(resolved)}<button class="lesson-link" data-page-link="diagnostics">До діагностичного центру →</button></div></div>`;
    });
  }

  /** Mistakes from lazily loaded banks showed a raw id and no correct answer: load their banks, then redraw. */
  async function completeErrorLogContent() {
    const missing = ctx.state.attempts.filter(a => !a.correct && a.question && !ctx.questionById(a.question));
    if (!missing.length) return;
    // Non-enumerable: a UI flag must never be written into saved progress.
    Object.defineProperty(ctx.state, 'errorLogLoading', {value: true, writable: true, enumerable: false, configurable: true}); ctx.renderErrorLog();
    try {
    const subjects = [...new Set(missing.map(a => a.subject || ctx.topicById(a.topic)?.subjectId).filter(Boolean))];
    await Promise.all(subjects.map(id => ctx.ensureSubjectContent(id)));
    if (ctx.state.attempts.some(a => !a.correct && a.question && !ctx.questionById(a.question))) await ctx.ensureAllOfficialContent();
    } finally { ctx.state.errorLogLoading = false; }
    if ($('#page-errors')?.classList.contains('active')) ctx.renderErrorLog();
  }

  /** After a reload the placement page showed only «Почати»; keep the last result visible on its start screen. */
  function renderLastPlacement() {
    const start = $('#placement-start'); if (!start) return;
    let box = $('#placement-last');
    const last = ctx.state.lastPlacementResult;
    if (!last?.at) { box?.remove(); return; }
    if (!box) { box = document.createElement('div'); box.id = 'placement-last'; box.className = 'placement-last'; start.prepend(box); }
    const titles = ids => (ids || []).map(id => ctx.topicById(id)?.title).filter(Boolean);
    const start3 = titles(last.suggested).slice(0, 3);
    const when = new Date(last.at).toLocaleDateString('uk-UA', {day: 'numeric', month: 'long'});
    box.innerHTML = `<div class="eyebrow">ОСТАННІЙ РЕЗУЛЬТАТ · ${escapeHTML(when)}</div><p>${countUk(last.answered || 0, FORMS.task)}. ${start3.length ? `Почати варто з: <b>${start3.map(escapeHTML).join(', ')}</b>.` : 'Помилок не було — можна рухатися далі за планом.'}</p>${start3.length ? `<button type="button" class="secondary-button" data-route-topic="${escapeAttr(last.suggested[0])}">Відкрити першу тему</button>` : ''}`;
  }

  /** The app's own confirmation dialog (a native confirm() looks foreign in the PWA). */
  function askConfirm(message, {ok = 'Так', cancel = 'Скасувати', danger = false} = {}) {
    return new Promise(resolve => {
      const dialog = document.createElement('dialog');
      dialog.className = 'confirm-dialog';
      dialog.setAttribute('aria-labelledby', 'confirm-dialog-text');
      dialog.innerHTML = `<p id="confirm-dialog-text">${escapeHTML(message)}</p><div class="confirm-dialog-actions"><button type="button" class="secondary-button" data-confirm="no">${escapeHTML(cancel)}</button><button type="button" class="${danger ? 'danger-button' : 'primary-button'}" data-confirm="yes">${escapeHTML(ok)}</button></div>`;
      const opener = document.activeElement;
      let settled = false;
      const done = value => { if (settled) return; settled = true; dialog.close(); dialog.remove(); opener?.focus?.(); resolve(value); };
      // Closed from outside (finished exam, swipe-back): settle as «no» instead of leaving the caller hanging.
      dialog.addEventListener('close', () => { if (!settled) { settled = true; dialog.remove(); resolve(false); } });
      dialog.addEventListener('click', event => { const b = event.target.closest('[data-confirm]'); if (b) done(b.dataset.confirm === 'yes'); });
      dialog.addEventListener('cancel', event => { event.preventDefault(); done(false); });
      document.body.append(dialog);
      if (dialog.showModal) { dialog.showModal(); dialog.querySelector('[data-confirm="yes"]').focus(); }
      else resolve(confirm(message));
    });
  }

  async function clearErrorLog() {
    if (!await askConfirm('Очистити журнал помилок? Записи до цього моменту буде приховано, попередні сигнали видалено. Спроби для оцінки прогресу залишаться.', {ok: 'Очистити', danger: true})) return;
    ctx.state.errorLogClearedAt = Date.now();
    ctx.state.hypotheses = [];
    ctx.saveState();
    ctx.renderErrorLog();
    showToast('Журнал помилок очищено');
  }

  return {openLesson, goLessonStep, openDiagnostic, completeErrorLogContent, renderLastPlacement, askConfirm, clearErrorLog};
}
