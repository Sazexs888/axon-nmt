// Offline full-text search over lessons, questions and cards (typo tolerant).

function normalizeSearchText(value) {
  return String(value || '').toLocaleLowerCase('uk-UA')
    .replace(/[’ʼʹ`']/g, '').replace(/ё/g, 'е');
}

function searchWordDistanceAtMostOne(a, b) {
  if (Math.abs(a.length - b.length) > 1) return false;
  let i = 0, j = 0, edits = 0;
  while (i < a.length && j < b.length) {
    if (a[i] === b[j]) { i++; j++; continue; }
    if (++edits > 1) return false;
    if (a.length > b.length) i++;
    else if (b.length > a.length) j++;
    else { i++; j++; }
  }
  return edits + Number(i < a.length || j < b.length) <= 1;
}

// Function words carry no meaning on their own: «на» would match half of the bank.
const STOP_WORDS = new Set(['і', 'й', 'та', 'а', 'але', 'в', 'у', 'на', 'з', 'із', 'зі', 'до', 'по', 'за', 'що', 'як', 'не', 'чи', 'від', 'для', 'про', 'the', 'a', 'an', 'of', 'to', 'in', 'on', 'and', 'or', 'is']);

export function searchLearning(content, query, subjectFilter = 'all') {
  const allWords = normalizeSearchText(query).match(/[\p{L}\p{N}ʼ]+/gu) || [];
  const meaningful = allWords.filter(word => !STOP_WORDS.has(word));
  const words = meaningful.length ? meaningful : (allWords.length === 1 && allWords[0].length >= 2 && !STOP_WORDS.has(allWords[0]) ? allWords : []);
  if (!words.length) return [];
  const matchScore = value => {
    const normalized = normalizeSearchText(value);
    const tokens = normalized.match(/[\p{L}\p{N}ʼ]+/gu) || [];
    let score = 0;
    for (const word of words) {
      // Words of one or two characters («x», «на») only match a whole token; longer
      // words may match inside a token (prefix or infix) or tolerate one typo.
      const hit = tokens.some(token => (word.length < 3 ? token === word : token.includes(word)) ||
        (word.length >= 4 && token.length >= 4 && word.includes(token)) ||
        (word.length >= 5 && token.length >= 5 && searchWordDistanceAtMostOne(token, word)));
      if (!hit) return 0;
      score++;
    }
    if (normalized.includes(normalizeSearchText(query).trim())) score += words.length;
    return score;
  };
  const found = [];
  for (const subject of content.subjects || []) for (const topic of subject.topics || []) {
    if (subjectFilter !== 'all' && subject.id !== subjectFilter) continue;
    const lesson = topic.lesson || {};
    const text = [subject.title, topic.title, ...(lesson.summary || []), ...(lesson.explain_from_zero || []), ...(lesson.full_explanation || [])].join(' ');
    const score = matchScore(text);
    if (score) found.push({kind: 'lesson', subject: subject.id, topic: topic.id, title: topic.title, score});
    for (const q of subject.questions || []) if (q.topic === topic.id) {
      const qText = [topic.title, q.prompt, ...(q.choices || []), ...(q.left || []), ...(q.right || []), ...(q.items || []), q.explanation, q.detailed_explanation?.steps].flat().join(' ');
      const qScore = matchScore(qText);
      if (qScore) found.push({kind: 'question', subject: subject.id, topic: topic.id, question: q.id, title: q.prompt, score: qScore});
    }
  }
  for (const card of content.cards || []) {
    if (subjectFilter !== 'all' && card.subject !== subjectFilter) continue;
    const score = matchScore(`${card.front} ${card.back}`);
    if (score) found.push({kind: 'card', subject: card.subject, topic: card.topic, card: card.id, title: card.front, score});
  }
  return found.sort((a, b) => b.score - a.score).slice(0, 50);
}
