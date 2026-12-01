// Question purposes: a question is used in a scenario only if it explicitly carries
// that purpose (questions[].purposes). There is no implicit default.

export const PURPOSES = Object.freeze(['practice', 'lesson_check', 'diagnostic', 'exam']);
export const hasPurpose = (question, purpose) => Array.isArray(question?.purposes) && question.purposes.includes(purpose);
export const questionsFor = (purpose, questions) => questions.filter(q => hasPurpose(q, purpose));
/** Random practice must not leak demo-exam or lesson-check items into a mixed quiz. */
export const isEligibleRandomQuestion = question => hasPurpose(question, 'practice') && !hasPurpose(question, 'exam') && !hasPurpose(question, 'lesson_check');

export function selectTopicQuiz(questions, topicIds, count = 10, random = Math.random) {
  const pool = questions.filter(q => topicIds.includes(q.topic) && hasPurpose(q, 'practice') && !hasPurpose(q, 'exam') && !hasPurpose(q, 'lesson_check'));
  return randomSample(pool, Math.min(Math.max(1, Number(count) || 1), pool.length), random);
}

/** Uniform sampling without replacement, used for short mixed practice sessions. */
export function randomSample(items, limit = 20, random = Math.random) {
  const result = Array.isArray(items) ? [...items] : [];
  for (let i = result.length - 1; i > 0; i--) {
    const draw = Number(random());
    const j = Math.min(i, Math.max(0, Math.floor((Number.isFinite(draw) ? draw : 0) * (i + 1))));
    [result[i], result[j]] = [result[j], result[i]];
  }
  const n = Number.isFinite(Number(limit)) ? Math.max(0, Math.floor(Number(limit))) : 20;
  return result.slice(0, n);
}
