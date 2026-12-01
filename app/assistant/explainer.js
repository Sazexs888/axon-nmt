function text(value) {
  if (typeof value === 'string') return value;
  if (!value) return '';
  return value.text || value.idea || value.answer || '';
}
function steps(question) {
  const e = question?.explanation;
  if (e && typeof e === 'object' && Array.isArray(e.steps)) return e.steps.filter(Boolean);
  if (Array.isArray(question?.explanationSteps)) return question.explanationSteps.filter(Boolean);
  return [];
}
export function makeOfflineAssistant(question, selected = null, attempted = false) {
  const e = question?.explanation;
  const allSteps = steps(question);
  const hint = question?.hint || 'Почни з правила, яке перевіряє ця тема.';
  const wrong = e && typeof e === 'object' ? (e.wrong_options || e.wrongOptions || []) : [];
  const chosenWrong = selected !== null && wrong[selected] ? wrong[selected] : '';
  return {
    start: hint,
    more: attempted ? (allSteps[0] || hint) : 'Спробуй назвати правило або величину, яка пов’язує умову із запитанням.',
    wrong: attempted ? (chosenWrong || 'Порівняй свій варіант із кроками розв’язання та знайди перше місце, де змінився знак або правило.') : 'Спочатку дай власну відповідь — тоді можна буде розібрати саме цей варіант.',
    simple: attempted && e && typeof e === 'object' ? (e.idea || e.explanation || hint) : 'Порівняй відомі дані із запитанням і знайди одну ознаку, яку можна перевірити.',
    similar: question?.relatedLesson?.title ? `Повтори приклад у уроці «${question.relatedLesson.title}».` : 'Після спроби відкрий урок цієї теми й виконай приклад із нього.',
    full: attempted ? [text(e), ...allSteps].filter(Boolean).join(' ') : 'Повний розбір відкриється після твоєї спроби.'
  };
}
