import {canonicalAnswer} from '../core/scoring.js';
// Rendering and filtering UI for the learner's mistake journal.
export function createErrorLogView({$, getContent, getState, allTopics, topicById,
  questionById, fillSelect, filterErrorLog, escapeHTML, escapeAttr,
  emptyStateMarkup, attemptAnswerLabel, hypothesisText, responseDisplay,
  modeLabels, lessonOrPracticeButton, pluralUk = (n, forms) => {
    const mod10 = n % 10, mod100 = n % 100;
    return forms[(mod10 === 1 && mod100 !== 11) ? 0 : (mod10 >= 2 && mod10 <= 4 && (mod100 < 10 || mod100 >= 20)) ? 1 : 2];
  }}) {
  // Long histories (hundreds of mistakes) are shown in pages of 50.
  const PAGE = 50;
  let limit = PAGE;
  let lastFilterKey = '';
  function renderErrorLog(options = {}) {
    const content = getContent();
    const state = getState();
    const subject = $('#log-subject').value || '';
    const topicValue = $('#log-topic').value || '';
    const typeValue = $('#log-type').value || '';
    fillSelect($('#log-subject'), [['', 'Усі предмети'], ...content.subjects.map(row => [row.id, row.title])], subject);
    const topics = allTopics().filter(topic => !subject || topic.subjectId === subject);
    fillSelect($('#log-topic'), [['', 'Усі теми'], ...topics.map(topic => [topic.id, topic.title])], topicValue);
    const withTypeIds = state.attempts.map(attempt => ({...attempt, errorTypeId: attempt.errorTypeId || questionById(attempt.question)?.error_type || ''}));
    const visible = filterErrorLog(withTypeIds, {clearedAt: state.errorLogClearedAt || 0});
    const typeTitles = Object.fromEntries((content.error_types || []).map(type => [type.id, type.title]));
    const usedIds = new Set(visible.map(attempt => attempt.errorTypeId).filter(Boolean));
    const typedOptions = (content.error_types || []).filter(type => usedIds.has(type.id)).map(type => [type.id, type.title]);
    const legacyOptions = [...new Set(visible.filter(attempt => !attempt.errorTypeId).map(attempt => attempt.errorType).filter(Boolean))].sort().map(type => [`legacy:${type}`, type]);
    fillSelect($('#log-type'), [['', 'Будь-яка'], ...typedOptions, ...legacyOptions], typeValue);
    const selectedType = $('#log-type').value;
    const typeFilter = selectedType.startsWith('legacy:') ? {errorType: selectedType.slice(7)} : {errorTypeId: selectedType};
    const entries = filterErrorLog(withTypeIds, {
      subject: $('#log-subject').value, topic: $('#log-topic').value,
      period: $('#log-period').value, ...typeFilter, clearedAt: state.errorLogClearedAt || 0,
    });
    const box = $('#error-log');
    const filterKey = [$('#log-subject').value, $('#log-topic').value, $('#log-period').value, selectedType, state.errorLogClearedAt || 0].join('|');
    if (filterKey !== lastFilterKey && !options.more) limit = PAGE;
    lastFilterKey = filterKey;
    if (box.addEventListener && !box.moreBound) {
      box.moreBound = true;
      box.addEventListener('click', event => { if (event.target.closest('[data-error-log-more]')) { limit += PAGE; renderErrorLog({more: true}); } });
    }
    // Nothing to clear yet: the red button on an empty journal only invited a pointless confirmation.
    const clearButton = $('#clear-log');
    if (clearButton) clearButton.disabled = !visible.length;
    if (!entries.length) {
      box.innerHTML = emptyStateMarkup('Тут поки тихо', visible.length
        ? 'За цими фільтрами помилок немає.'
        : state.errorLogClearedAt
          ? 'Журнал очищено. Нові неправильні відповіді з’являться тут.'
          : 'Після неправильної відповіді тут з’явиться завдання й пояснення.',
      'До тренування', 'practice');
      return;
    }
    const groups = new Map();
    for (const attempt of entries) {
      const question = questionById(attempt.question);
      const key = attempt.topic || question?.topic || 'без теми';
      const row = groups.get(key) || {topic: topicById(key), skills: new Set(), count: 0};
      (question?.skills || attempt.skills || []).forEach(skill => row.skills.add(skill)); row.count += 1; groups.set(key, row);
    }
    const groupedMarkup = `<div class="error-groups"><h3>Групування помилок</h3>${[...groups.entries()].map(([id, row]) => `<div class="error-group"><span><b>${escapeHTML(row.topic?.title || id)}</b><small>${row.count} ${pluralUk(row.count, ['помилка','помилки','помилок'])}</small></span><button class="lesson-link" data-weak-topic="${escapeAttr(id)}">Потренувати схожі →</button></div>`).join('')}</div>`;
    const hypothesesByTrigger = new Map(state.hypotheses.map(row => [row.triggerAttempt, row]));
    const hypothesesById = new Map(state.hypotheses.map(row => [row.id, row]));
    const remaining = Math.max(0, entries.length - limit);
    box.innerHTML = groupedMarkup + entries.slice(0, limit).map(attempt => {
      const question = questionById(attempt.question);
      const topic = topicById(attempt.topic);
      const yours = attemptAnswerLabel(attempt, question);
      const hypothesis = hypothesesByTrigger.get(attempt.id)
        || (attempt.hypothesis && hypothesesById.get(attempt.hypothesis));
      const hypothesisMarkup = hypothesis
        ? `<div><span class="hypothesis-status ${escapeAttr(hypothesis.status)}">${attempt.hypothesis ? 'діагностика · ' : ''}${escapeHTML(hypothesisText(hypothesis))}</span>${hypothesis.status === 'open' && !attempt.hypothesis ? ` <button class="lesson-link" data-diagnostic="${escapeAttr(hypothesis.id)}">Діагностичне завдання →</button>` : ''}</div>`
        : '';
      const timestamp = new Date(Number(attempt.timestamp));
      const validTimestamp = Number.isFinite(timestamp.getTime());
      const when = validTimestamp ? timestamp.toLocaleString('uk-UA', {day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit'}) : 'час не вказано';
      const errorLabel = typeTitles[attempt.errorTypeId] || attempt.errorType || '—';
      const correctAnswer = question ? responseDisplay(question, canonicalAnswer(question)) : '';
      const mode = escapeHTML(modeLabels[attempt.mode] || attempt.mode || '');
      return `<article class="log-entry"><header><span>${escapeHTML(topic?.subjectTitle || '')} · ${escapeHTML(topic?.title || attempt.topic)}</span><time${validTimestamp ? ` datetime="${escapeAttr(timestamp.toISOString())}"` : ''}>${escapeHTML(when)} · ${mode}</time></header><div class="log-prompt">${escapeHTML(question?.prompt || (getState().errorLogLoading ? 'Завантажую умову завдання…' : `Завдання ${attempt.question}`))}</div><div class="log-answer">Твоя відповідь: <b>${escapeHTML(yours)}</b>${question ? ` · правильна: <b>${escapeHTML(correctAnswer)}</b>` : ''}</div>${errorLabel !== '—' ? `<div class="log-answer">Можлива причина: ${escapeHTML(errorLabel)}</div>` : ''}${hypothesisMarkup}<div class="log-entry-actions">${question ? `<button class="lesson-link" data-open-question="${escapeAttr(question.id)}">Розв’язати ще раз →</button> ` : ''}${lessonOrPracticeButton(topic, topic?.lesson ? 'Відкрити урок' : 'Тренувати тему')}</div></article>`;
    }).join('') + (remaining ? `<button type="button" class="secondary-button error-log-more" data-error-log-more>Показати ще ${Math.min(PAGE, remaining)} із ${remaining}</button>` : '');
  }

  return {renderErrorLog};
}
