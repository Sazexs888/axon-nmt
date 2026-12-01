export const EXAM_DRAFT_KEY = 'vektor-exam-draft-v1';

export function parseExamDraft(value, poolIds, participantId, contentVersion) {
  if (!value || value.mode !== 'exam' || value.participantId !== participantId || value.contentVersion !== contentVersion
    || !Array.isArray(value.questionIds) || value.questionIds.length !== poolIds.length
    || value.questionIds.some((id, index) => id !== poolIds[index])
    || !Number.isInteger(value.poolIndex) || value.poolIndex < 0 || value.poolIndex >= poolIds.length
    || !value.picks || typeof value.picks !== 'object' || Array.isArray(value.picks)) return null;
  return {...value, picks: Object.fromEntries(Object.entries(value.picks).filter(([id, pick]) => poolIds.includes(id) && pick && typeof pick === 'object'))};
}

export function serializeExamDraft({participantId, contentVersion, questionIds, poolIndex, picks, started}) {
  return JSON.stringify({mode:'exam', participantId, contentVersion, questionIds, poolIndex, picks, started});
}
