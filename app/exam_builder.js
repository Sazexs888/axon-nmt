// Builds a subject-specific 2026 practice set only from the imported official demo bank.
export const NMT_2026_SUBJECTS = Object.freeze({
  math: Object.freeze({source: 'ucocyao-nmt-2026-math-demo', target: 22, title: 'Математика'}),
  ukrainian: Object.freeze({source: 'ucocyao-nmt-2026-ukrainian-demo', target: 30, title: 'Українська мова'}),
  history: Object.freeze({source: 'ucocyao-nmt-2026-history-demo', target: 30, title: 'Історія України'}),
  english: Object.freeze({source: 'ucocyao-nmt-2026-english-demo', target: 32, title: 'Англійська мова'}),
});

export function buildNmt2026Practice(subjectId, questions) {
  const spec = NMT_2026_SUBJECTS[subjectId];
  if (!spec) throw new Error(`Невідомий предмет: ${subjectId}`);
  const selected = questions
    .filter(question => question.source === spec.source)
    .sort((a, b) => Number(a.original_number) - Number(b.original_number))
    .slice(0, spec.target)
    .map(question => ({...question, subjectId}));
  return {
    subjectId,
    title: spec.title,
    target: spec.target,
    questions: selected,
    complete: selected.length === spec.target,
    timerSeconds: 60 * 60,
  };
}
