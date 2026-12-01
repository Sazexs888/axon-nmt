// Weekly study planner.

export const LEARNING_MINUTES = Object.freeze({card: 0.3, question: 1.5, lesson: 8});

/**
 * Seven-day plan from today. Weak topics first, subjects alternate, due cards are
 * spread evenly. `options.examDate` (YYYY-MM-DD) ends the plan: days after the exam
 * are returned as rest days (`afterExam: true`, nothing scheduled).
 */
export function weeklyPlan(topics, mastery = {}, attempts = [], minutesPerDay = 20, due = 0, options = {}) {
  const today = options.today ? new Date(options.today) : new Date();
  today.setHours(0, 0, 0, 0);
  const exam = typeof options.examDate === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(options.examDate) ? new Date(`${options.examDate}T00:00:00`) : null;
  const studyDays = exam && Number.isFinite(exam.getTime()) ? Math.max(0, Math.min(7, Math.round((exam - today) / 86400000))) : 7;
  const weak = topics.map((topic, order) => ({topic, order, p: mastery[topic.id]?.p, n: mastery[topic.id]?.n || 0, errors: attempts.filter(a => a.topic === topic.id && !a.correct).length}))
    .sort((a, b) => ((a.n ? a.p : 0.35) - (b.n ? b.p : 0.35)) || (b.errors - a.errors) || (a.order - b.order));
  const requested = Number(minutesPerDay);
  const daily = Number.isFinite(requested) && requested > 0 ? Math.max(5, Math.min(180, Math.round(requested))) : 20;
  let remaining = Math.max(0, Math.floor(Number(due) || 0));
  const bySubject = new Map();
  for (const row of weak) {
    const id = row.topic.subjectId || 'all';
    if (!bySubject.has(id)) bySubject.set(id, []);
    bySubject.get(id).push(row);
  }
  const subjectIds = [...bySubject.keys()];
  const subjectWeights = Object.fromEntries(subjectIds.map(id => {
    const rows = bySubject.get(id);
    return [id, rows.reduce((sum, row) => sum + (1 - (row.n ? row.p : 0.35)) + Math.min(row.errors, 4) * 0.05, 0) / rows.length];
  }));
  const served = Object.fromEntries(subjectIds.map(id => [id, 0]));
  let tieCursor = 0;
  let previousSubject = null;
  return Array.from({length: 7}, (_, i) => {
    if (i >= studyDays) return {day: i, minutes: 0, reviewCards: 0, topics: [], lessonMinutes: 0, questionCount: 0, questionMinutes: 0, estimatedMinutes: 0, afterExam: i > studyDays || !exam, examDay: Boolean(exam) && i === studyDays};
    const available = subjectIds.filter(id => bySubject.get(id).length);
    const alternates = available.length > 1 ? available.filter(id => id !== previousSubject) : available;
    const candidates = alternates.length ? alternates : available;
    const candidateOrder = [...candidates].sort((a, b) => served[a] / Math.max(0.01, subjectWeights[a]) - served[b] / Math.max(0.01, subjectWeights[b]));
    const bestScore = candidateOrder.length ? served[candidateOrder[0]] / Math.max(0.01, subjectWeights[candidateOrder[0]]) : 0;
    const tied = candidateOrder.filter(id => Math.abs(served[id] / Math.max(0.01, subjectWeights[id]) - bestScore) < 0.15);
    const subjectId = tied.length ? [...subjectIds.slice(tieCursor), ...subjectIds.slice(0, tieCursor)].find(id => tied.includes(id)) : candidateOrder[0];
    const row = subjectId ? bySubject.get(subjectId).shift() : null;
    if (subjectId) { served[subjectId]++; tieCursor = (subjectIds.indexOf(subjectId) + 1) % subjectIds.length; previousSubject = subjectId; }
    const topic = row?.topic;
    const lessonMinutes = daily >= LEARNING_MINUTES.lesson + LEARNING_MINUTES.question ? LEARNING_MINUTES.lesson : 0;
    const afterLesson = Math.max(0, daily - lessonMinutes);
    const capacity = Math.floor(afterLesson / LEARNING_MINUTES.card);
    const reviewCards = Math.min(capacity, Math.ceil(remaining / Math.max(1, studyDays - i)));
    remaining -= reviewCards;
    const questionCount = topic ? Math.floor(Math.max(0, afterLesson - reviewCards * LEARNING_MINUTES.card) / LEARNING_MINUTES.question) : 0;
    const questionMinutes = questionCount * LEARNING_MINUTES.question;
    const estimatedMinutes = Math.round((lessonMinutes + questionMinutes + reviewCards * LEARNING_MINUTES.card) * 10) / 10;
    return {day: i, minutes: daily, reviewCards, topics: topic ? [topic.id] : [], lessonMinutes,
      questionCount, questionMinutes, estimatedMinutes};
  });
}
