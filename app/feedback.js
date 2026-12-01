// Rendering of answer explanations and error reviews.
import {explanationText} from './core/scoring.js';
// The factory keeps UI rendering independent from the application orchestration.
import {canonicalAnswer} from './core/scoring.js';

export function createFeedbackRenderer({getContent, getState, topicById, questionById, lessonOrPracticeButton, escapeHTML, responseDisplay, misconceptionForResponse}) {
  function detailedMarkup(question) {
    const content = getContent();
    const detail = question.detailed_explanation;
    const subjectId = question.subjectId || content.subjects.find(subject => subject.questions.some(item => item.id === question.id))?.id;
    const type = question.type || 'single_choice';
    const guide = content.task_guides?.[`${subjectId}:${type}`];
    if (!detail && !guide) return '';
    const notes = detail?.distractor_notes || {};
    const rows = Object.entries(notes).map(([index, note]) => {
      const label = question.type === 'matching' ? question.left?.[Number(index)] : question.type === 'ordering' ? question.items?.[Number(index)] : question.type === 'short_answer' ? 'Типова помилка' : question.choices?.[Number(index)];
      return `<li>${label ? `<b>${escapeHTML(label)}</b> — ` : ''}${escapeHTML(note)}</li>`;
    }).join('');
    const section = (title, text) => text ? `<section class="explanation-step"><h4>${title}</h4><p>${escapeHTML(text)}</p></section>` : '';
    const structured = detail ? `${section('Дано', detail.given)}${section('Ідея', detail.idea)}${detail.steps?.length ? `<section class="explanation-step"><h4>Розв’язання</h4><ol>${detail.steps.map(x => `<li>${escapeHTML(x)}</li>`).join('')}</ol></section>` : ''}${section('Відповідь', detail.answer)}${section('Перевірка', detail.check)}${section('Типова помилка', detail.common_mistake)}` : '';
    const reviewNote = question.explanation_review_status === 'not_reviewed_by_teacher' ? '<p class="privacy-note">Пояснення створене автором і ще не перевірене вчителем. Ключ відповіді взято з офіційного джерела.</p>' : '';
    return `${detail ? `<details class="detailed-explanation"><summary>Детальніше · пояснення кроків і помилок</summary>${reviewNote}${structured}${rows ? `<section class="explanation-step"><h4>Чому інші варіанти не підходять</h4><ul>${rows}</ul></section>` : ''}</details>` : ''}${guide ? `<details class="task-guide"><summary>Як розв’язувати такий тип · ${escapeHTML(guide.title)}</summary><ol>${guide.steps.map(x => `<li>${escapeHTML(x)}</li>`).join('')}</ol><b>Типові пастки</b><ul>${guide.traps.map(x => `<li>${escapeHTML(x)}</li>`).join('')}</ul><p>${escapeHTML(guide.time_tip)}</p></details>` : ''}`;
  }

  function errorReviewMarkup(question, response, score, max, history) {
    const content = getContent();
    const state = getState();
    const attempts = history || state.attempts;
    const topic = topicById(question.topic);
    const typeId = question.error_type || question.errorTypeId || '';
    const previous = attempts.filter(attempt => !attempt.correct && attempt.topic === question.topic &&
      (attempt.errorTypeId || questionById(attempt.question)?.error_type) === typeId);
    const since = Date.now() - 7 * 24 * 60 * 60 * 1000;
    const recentCount = previous.filter(attempt => Number(attempt.timestamp) >= since).length;
    const examples = previous.slice(0, 3).map(attempt => `<li>${new Date(attempt.timestamp).toLocaleDateString('uk-UA')}: ${escapeHTML(attempt.chosenText || attempt.responseText || 'відповідь збережена без текстового подання')}</li>`).join('');
    const summary = topic?.lesson?.summary?.length ? `<section><b>Правило теми</b><ul>${topic.lesson.summary.map(point => `<li>${escapeHTML(point)}</li>`).join('')}</ul>${lessonOrPracticeButton(topic, 'Відкрити урок')}</section>` : '';
    const studentAnswer = response == null ? 'Без відповіді' : responseDisplay(question, response);
    const misconceptionId = misconceptionForResponse(question, response);
    const misconception = (content.math_misconceptions || []).find(row => row.id === misconceptionId);
    const misconceptionNote = misconception ? `<section class="hypothesis-box"><b>Обережна підказка за вибором</b><p>Схоже, цей вибір може бути пов’язаний із темою «${escapeHTML(misconception.title_uk)}».</p><p>${escapeHTML(misconception.remediation_uk)}</p>${topic?.lesson ? lessonOrPracticeButton(topic, 'Переглянути урок із цієї теми') : ''}</section>` : '';
    return `<section class="error-review-card"><h4>${escapeHTML(topic?.title || question.topic)} · ${escapeHTML(question.prompt)}</h4><p><b>Твоя відповідь:</b> ${escapeHTML(studentAnswer)}<br><b>Правильна відповідь:</b> ${escapeHTML(responseDisplay(question, canonicalAnswer(question)))}<br><b>Бал:</b> ${score}/${max}</p><p><b>Розбір:</b> ${escapeHTML(explanationText(question))}</p>${misconceptionNote}${detailedMarkup(question)}${summary}<section><b>Твої попередні помилки</b><p>За цим типом у темі — ${previous.length} загалом; за останні 7 днів — ${recentCount}.</p>${examples ? `<ol>${examples}</ol>` : '<p>Попередніх помилок такого типу поки немає.</p>'}</section></section>`;
  }

  return {detailedMarkup, errorReviewMarkup};
}
