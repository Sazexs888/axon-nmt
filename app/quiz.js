// One-question quiz UI shared by lesson checks and diagnostic probes.
export function createQuizRenderer(deps) {
  const {escapeHTML, topicById, formatNumericOption, showToast, getState,
    playFeedbackSound, detailedMarkup, errorReviewMarkup} = deps;

  function renderQuiz(container, question, onAnswer) {
    container.innerHTML = `<div class="question-topic">${escapeHTML(topicById(question.topic)?.title?.toLocaleUpperCase('uk-UA') || '')}</div><h2>${escapeHTML(question.prompt)}</h2><div class="answer-list">${question.choices.map((c, i) => `<button class="answer-option" data-quiz-answer="${i}" aria-pressed="false"><span class="answer-letter" aria-hidden="true">${(/^eng/.test(question.subjectId || topicById(question.topic)?.subjectId || question.topic || '') ? 'ABCDEFGH' : 'АБВГДЕЄЖ')[i] || i + 1}</span>${escapeHTML(formatNumericOption(c))}</button>`).join('')}</div><div class="quiz-actions"><button class="subtle-button" data-quiz-hint>Підказка <span aria-hidden="true">?</span></button><button class="primary-button" data-quiz-submit disabled>Перевірити відповідь <span>→</span></button></div><div class="answer-feedback" data-quiz-feedback role="status" aria-live="polite" hidden></div>`;
    const started = Date.now();
    let chosen = null;
    let submitted = false;
    const options = [...container.querySelectorAll('[data-quiz-answer]')];
    const submit = container.querySelector('[data-quiz-submit]');
    options.forEach(o => o.addEventListener('click', () => {
      chosen = Number(o.dataset.quizAnswer);
      options.forEach(x => { const on = x === o; x.classList.toggle('selected', on); x.setAttribute('aria-pressed', String(on)); });
      submit.disabled = false;
    }));
    container.addEventListener('keydown', event => {
      if (event.target !== container || event.altKey || event.ctrlKey || event.metaKey) return;
      if (/^[1-5]$/.test(event.key) && !submitted) {
        const option = options[Number(event.key) - 1];
        if (option) { event.preventDefault(); option.click(); }
        return;
      }
      if (event.key !== 'Enter') return;
      if (!submitted && chosen !== null) {
        event.preventDefault(); submit.click();
      } else if (submitted) {
        const action = container.querySelector('[data-quiz-feedback] button:not([disabled])');
        if (action) { event.preventDefault(); action.click(); }
      }
    });
    container.querySelector('[data-quiz-hint]').addEventListener('click', () => showToast(question.hint));
    submit.addEventListener('click', () => {
      if (submitted || chosen === null) return;
      submitted = true;
      const correct = chosen === question.answer;
      const previousAttempts = [...getState().attempts];
      playFeedbackSound(correct);
      options.forEach(o => { o.disabled = true; const i = Number(o.dataset.quizAnswer); if (i === question.answer) o.classList.add('correct'); else if (i === chosen) o.classList.add('incorrect'); });
      submit.hidden = true;
      const feedback = container.querySelector('[data-quiz-feedback]');
      feedback.hidden = false;
      feedback.className = `answer-feedback${correct ? '' : ' wrong'}`;
      const extra = onAnswer({correct, chosen, seconds: Math.max(1, Math.round((Date.now() - started) / 1000))});
      feedback.innerHTML = correct
        ? `<b>Правильно.</b> ${escapeHTML(question.explanation)}${detailedMarkup(question)}${extra || ''}`
        : `<b>Поки ні.</b>${errorReviewMarkup(question, chosen, 0, 1, previousAttempts)}${extra || ''}`;
    });
  }

  return {renderQuiz};
}
