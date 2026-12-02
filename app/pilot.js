/** Local-only helpers for the optional classroom pilot. */
export function validPilotCode(value) {
  // P01–P99 (codes already issued) or an unguessable P + 8 hex digits (security audit MED-4).
  return /^P(?:0[1-9]|[1-9][0-9]|[0-9A-F]{8})$/i.test(String(value || '').trim());
}

/** Stable FNV-1a parity assignment; the code is a pseudonym, never personal data. */
export function pilotVariant(code) {
  const normalized = String(code || '').trim().toUpperCase();
  if (!validPilotCode(normalized)) throw new Error('Код пілоту має бути у форматі P01–P99 або P та 8 символів.');
  let hash = 0x811c9dc5;
  for (const char of `${normalized}|protocol-v3`) {
    hash ^= char.charCodeAt(0);
    hash = Math.imul(hash, 0x01000193) >>> 0;
  }
  return hash % 2 === 0 ? 'frequency' : 'bkt_graph';
}

export function shouldRecordRecommendation(events, topicIds, now = Date.now(), intervalMs = 10 * 60 * 1000) {
  const key = [...topicIds].sort().join('|');
  return !(events || []).some(event => event.action === 'shown'
    && [...(event.shownTopicIds || [])].sort().join('|') === key
    && now - Number(event.timestamp) < intervalMs);
}

export function isPilotSubjectInScope(subjectId) {
  return subjectId === 'math';
}

export function pilotAttemptInScope(attempt) {
  return isPilotSubjectInScope(attempt?.subject);
}

export function restrictContentToMathPilot(content, officialBanks = []) {
  const math = (content.subjects || []).find(subject => subject.id === 'math');
  if (!math) throw new Error('У пілотному наборі має бути предмет математики.');
  const inScopeTopics = new Set((math.topics || []).filter(topic => topic.pilot_scope !== false).map(topic => topic.id));
  math.topics = (math.topics || []).filter(topic => inScopeTopics.has(topic.id));
  const officialIds = new Set(officialBanks.map(bank => bank.source?.id).filter(Boolean));
  for (const bank of officialBanks) {
    for (const question of bank.questions || []) {
      question.key_source = bank.source?.org || 'УЦОЯО';
      question.explanation_review_status = 'not_reviewed_by_teacher';
    }
  }
  math.questions = (math.questions || []).filter(question => inScopeTopics.has(question.topic)
    && question.pilot_scope !== false && (question.source === 'author-template'
    || question.purposes?.includes('lesson_check') || officialIds.has(question.source)));
  content.subjects = [math];
  const inScopeSkills = new Set((content.math_skills || []).filter(skill => inScopeTopics.has(skill.topic)).map(skill => skill.id));
  content.math_skills = (content.math_skills || []).filter(skill => inScopeSkills.has(skill.id));
  content.math_question_skill_overrides = Object.fromEntries(Object.entries(content.math_question_skill_overrides || {}).filter(([qid]) => math.questions.some(question => question.id === qid)));
  content.cards = (content.cards || []).filter(card => card.subject === 'math' && inScopeTopics.has(card.topic));
  content.task_guides = Object.fromEntries(Object.entries(content.task_guides || {}).filter(([key]) => key.startsWith('math:')));
  return content;
}

export function makePilotExport({participantId, exportedAt, contentVersion, bktVersion, variant, attempts, recommendationEvents, consentAt = null, pilotStartedAt = null, appVersion = 'unknown', sus = null}) {
  return {
    format: 'vektor-pilot', version: 1, participantId, exportedAt,
    contentVersion, bktVersion, variant, consentAt, pilotStartedAt, appVersion,
    attempts: [...(attempts || [])].filter(pilotAttemptInScope).map(a => pilotAttemptRow(a, participantId)),
    recommendationEvents: [...(recommendationEvents || [])].filter(pilotEventInScope).map(pilotEventRow),
    ...(sus ? {sus} : {}),
  };
}

/** One attempt in the research format (shared by the file export and the cloud upload). */
export function pilotAttemptRow(a, participantId) {
  return {
    id: a.id, participant_id: a.participantId || participantId, subject_id: a.subject,
    topic_id: a.topic, question_id: a.question, skill_ids: a.skills || [], response: a.response ?? a.chosenText,
    correct: a.correct === true ? 1 : a.correct === false ? 0 : null, score: a.score,
    max_score: a.max, seconds: a.seconds, timestamp_utc: Number.isFinite(Number(a.timestamp)) ? new Date(Math.round(Number(a.timestamp) / 1000) * 1000).toISOString() : null,
    mode: a.mode, content_version: a.contentVersion, error_type_id: a.errorTypeId || '',
    misconception_id: a.misconceptionId || '',
  };
}

export function pilotEventInScope(event) {
  return (!event.topicId || String(event.topicId).startsWith('math.'))
    && (event.shownTopicIds || []).every(id => String(id).startsWith('math.'));
}

export function pilotEventRow(event) {
  return {
    id: event.id, participantId: event.participantId, timestamp: event.timestamp,
    variant: event.variant, contentVersion: event.contentVersion, action: event.action,
    shownTopicIds: Array.isArray(event.shownTopicIds) ? event.shownTopicIds : [],
    ...(event.topicId ? {topicId: event.topicId} : {}),
  };
}
