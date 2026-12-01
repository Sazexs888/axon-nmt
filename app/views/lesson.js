export const LESSON_STEPS = [
  ['explain_from_zero', 'З нуля'],
  ['full_explanation', 'Повне пояснення'],
  ['worked_example', 'Приклад'],
  ['common_errors', 'Типові помилки'],
  ['check_question', 'Перевірка'],
];

export function createLessonView({$, getLessonView, getContent, getState,
  topicById, questionById, hasPurpose, escapeHTML, escapeAttr, renderQuiz,
  recordAnswer, afterWrongAnswer, saveState, refreshAfterAnswer}) {
  function renderLesson() {
    const lessonView = getLessonView();
    if (!lessonView) return;
    const topic = topicById(lessonView.topicId);
    const lesson = topic.lesson;
    const sources = getContent().sources || [];
    const sourceTitle = id => sources.find(source => source.id === id)?.title || id;
    $('#lesson-subject').textContent = `${topic.subjectTitle.toLocaleUpperCase('uk-UA')} · УРОК`;
    $('#lesson-title').textContent = topic.title;
    const requirements = (topic.requires || []).map(id => topicById(id)?.title).filter(Boolean);
    $('#lesson-meta').innerHTML = `${lesson.status === 'draft' ? '<span class="draft-badge">чернетка</span>Матеріал ще не перевірив учитель чи редактор. ' : ''}${requirements.length ? `Спирається на: ${escapeHTML(requirements.join(', '))}.` : 'Передумов у карті знань немає.'}`;
    $('#lesson-steps').innerHTML = LESSON_STEPS.map(([, label], index) => `<button class="lesson-step${lessonView.visited.has(index) && index !== lessonView.step ? ' done' : ''}" role="tab" aria-selected="${index === lessonView.step}" data-lesson-step="${index}"><b>${index + 1}</b><span>${label}</span></button>`).join('');
    const [key, label] = LESSON_STEPS[lessonView.step];
    const body = $('#lesson-body');
    const paragraphs = rows => rows.map(row => `<p>${escapeHTML(row)}</p>`).join('');
    if (key === 'explain_from_zero' || key === 'full_explanation') {
      body.innerHTML = `<h2>${label}</h2>${paragraphs(lesson[key])}`;
    } else if (key === 'worked_example') {
      const examples = [lesson.worked_example, ...(lesson.worked_examples || [])];
      body.innerHTML = `<h2>Розібрані приклади</h2>${examples.map((example, index) => `<section class="lesson-example"><h3>Приклад ${index + 1}</h3><div class="lesson-task">${escapeHTML(example.prompt)}</div><ol>${example.steps.map(step => `<li>${escapeHTML(step)}</li>`).join('')}</ol><div class="lesson-answer"><b>Відповідь:</b> ${escapeHTML(example.answer)}</div></section>`).join('')}`;
    } else if (key === 'common_errors') {
      body.innerHTML = `<h2>Типові помилки</h2>${lesson.common_errors.map(error => `<div class="lesson-error"><b>✗ ${escapeHTML(error.mistake)}</b><span>${escapeHTML(error.why)}</span></div>`).join('')}`;
    } else {
      const question = questionById(lesson.check_question);
      if (!question || !hasPurpose(question, 'lesson_check')) {
        body.innerHTML = '<p>Перевірочне завдання до цього уроку поки недоступне.</p>';
        return;
      }
      body.innerHTML = '<div id="lesson-quiz"></div>';
      renderQuiz($('#lesson-quiz'), question, ({correct, chosen, seconds}) => {
        const attempt = recordAnswer(question, question.subjectId, correct, seconds, {chosen, mode: 'lesson'});
        const next = correct
          ? '<div class="hypothesis-box">Одна правильна відповідь — добрий знак, але ще не доказ засвоєння. Закріпи тему в тренуванні.<div class="quiz-actions">' + `<button class="lesson-link" data-practice-topic="${escapeAttr(topic.id)}">Тренувати тему →</button></div></div>`
          : afterWrongAnswer(question, attempt);
        saveState();
        refreshAfterAnswer();
        return next;
      });
      if (lesson.summary?.length) body.insertAdjacentHTML('beforeend', `<section class="lesson-summary"><h3>Коротко про головне</h3><ul>${lesson.summary.map(row => `<li>${escapeHTML(row)}</li>`).join('')}</ul></section>`);
    }
    const references = lesson.references?.length
      ? ` Нормативне джерело: ${lesson.references.map(sourceTitle).map(escapeHTML).join(', ')}.` : '';
    const routeAction = getState().zeroRoute?.topicId === topic.id && getState().zeroRoute.stage === 'lesson' && lessonView.step === LESSON_STEPS.length - 1
      ? `<div class="quiz-actions"><button class="primary-button" data-zero-start="${escapeHTML(topic.id)}">Почати 3 базові завдання →</button></div>` : '';
    const ownNotes = /Власні конспекти/i.test(sourceTitle(lesson.source));
    const sourceLine = ownNotes ? (references ? references.trim() : '') : `Джерело тексту: ${escapeHTML(sourceTitle(lesson.source))}.${references}`;
    body.insertAdjacentHTML('beforeend', `${routeAction}${sourceLine ? `<div class="lesson-sources">${sourceLine}</div>` : ''}`);
    $('#lesson-prev').disabled = lessonView.step === 0;
    $('#lesson-next').hidden = lessonView.step === LESSON_STEPS.length - 1;
    $('#lesson-next').innerHTML = `Далі: ${LESSON_STEPS[Math.min(lessonView.step + 1, LESSON_STEPS.length - 1)][1].toLocaleLowerCase('uk-UA')} <span aria-hidden="true">→</span>`;
  }

  return {renderLesson};
}
