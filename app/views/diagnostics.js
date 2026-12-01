// Rendering for the prerequisite-diagnostic center.
export function createDiagnosticView({$, getState, topicById, questionById,
  attemptAnswerLabel, escapeHTML, hypothesisText, emptyStateMarkup,
  lessonOrPracticeButton}) {
  function diagnosticNextStep(hypothesis) {
    const topic = topicById(hypothesis.topic);
    const prerequisite = topicById(hypothesis.prerequisite);
    if (hypothesis.status === 'open') {
      const count = (hypothesis.evidence || []).length;
      return `<button class="primary-button" data-diagnostic="${escapeHTML(hypothesis.id)}">${count ? 'Пройти перевірку 2 із 2' : 'Почати перевірку 1 із 2'} <span aria-hidden="true">→</span></button>`;
    }
    if (hypothesis.status === 'supported') {
      return lessonOrPracticeButton(prerequisite, prerequisite?.lesson
        ? `Повторити урок «${prerequisite.title}»`
        : `Повторити «${prerequisite?.title || hypothesis.prerequisite}» у тренуванні`);
    }
    return lessonOrPracticeButton(topic, `Повернутися до «${topic?.title || hypothesis.topic}»`);
  }

  function renderDiagnosticCenter() {
    const box = $('#diagnostic-cases');
    const state = getState();
    const cases = state.hypotheses;
    if (!cases.length) {
      box.innerHTML = emptyStateMarkup('Перевірок поки немає', 'Після помилки система може запропонувати дві короткі проби базової навички. Одна помилка не є діагнозом.', 'Почати практику', 'practice');
      return;
    }
    // Focus: at most two open checks up front (already started ones first); the rest wait in a queue.
    const open = cases.filter(h => h.status === 'open').sort((a, b) => (b.evidence?.length || 0) - (a.evidence?.length || 0));
    const closed = cases.filter(h => h.status !== 'open');
    const card = hypothesis => {
      const topic = topicById(hypothesis.topic);
      const prerequisite = topicById(hypothesis.prerequisite);
      const evidence = Array.isArray(hypothesis.evidence) ? hypothesis.evidence : [];
      const count = Math.min(evidence.length, 2);
      const trigger = state.attempts.find(attempt => attempt.id === hypothesis.triggerAttempt);
      const triggerQuestion = trigger && questionById(trigger.question);
      const records = evidence.map((row, index) => {
        const question = questionById(row.question);
        const attempt = state.attempts.find(item => item.id === row.attemptId);
        const answer = question && attempt ? ` · твоя відповідь: «${escapeHTML(attemptAnswerLabel(attempt, question))}»` : '';
        return `<li>Перевірка ${index + 1}: ${escapeHTML(question?.prompt || 'завдання')}${answer} — <b>${row.correct ? 'правильно' : 'помилка'}</b></li>`;
      }).join('');
      const pending = hypothesis.status === 'open' ? `<li>Перевірка ${count + 1}: ще не пройдено</li>` : '';
      const triggerText = triggerQuestion ? ` (завдання «${escapeHTML(triggerQuestion.prompt)}»)` : '';
      return `<article class="panel diagnostic-case" aria-labelledby="case-${escapeHTML(hypothesis.id)}"><div class="eyebrow">${escapeHTML(topic?.subjectTitle || '')} · ${count}/2 ПЕРЕВІРКИ</div><h3 id="case-${escapeHTML(hypothesis.id)}">${escapeHTML(topic?.title || hypothesis.topic)} <span aria-hidden="true">←</span><span class="sr-only">, базова тема:</span> ${escapeHTML(prerequisite?.title || hypothesis.prerequisite)}</h3><p class="muted">Початкова помилка в темі «${escapeHTML(topic?.title || hypothesis.topic)}»${triggerText}. Вона лише запустила перевірку й не входить до двох проб.</p><ol class="diagnostic-probes">${records}${pending}</ol><p><span class="hypothesis-status ${escapeHTML(hypothesis.status)}">${escapeHTML(hypothesisText(hypothesis))}</span></p><div class="quiz-actions">${diagnosticNextStep(hypothesis)}<button class="lesson-link" data-page-link="errors">Журнал помилок →</button></div></article>`;
    };
    const queued = open.slice(2);
    box.innerHTML = open.slice(0, 2).map(card).join('')
      + (queued.length ? `<details class="panel diagnostic-queue"><summary>Ще ${queued.length} ${queued.length === 1 ? 'перевірка чекає' : queued.length < 5 ? 'перевірки чекають' : 'перевірок чекають'} у черзі</summary><p class="muted">Краще завершити поточні перевірки — тоді висновки будуть надійніші.</p>${queued.map(card).join('')}</details>` : '')
      + (closed.length ? `<h3 class="diagnostic-closed-heading">Завершені перевірки</h3>${closed.map(card).join('')}` : '');
  }

  return {diagnosticNextStep, renderDiagnosticCenter};
}
